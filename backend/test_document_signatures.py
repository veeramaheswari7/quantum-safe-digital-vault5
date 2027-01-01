
from pathlib import Path

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.api import documents
from app.api.security import get_current_user
from app.main import app

# --------------------------------------------------
# FAKE MONGODB COLLECTION
# --------------------------------------------------

class FakeCollection:

    def __init__(self, record=None):
        self.record = record
        self.inserted_document = None

    def find_one(self, query, projection=None):
        return self.record

    def insert_one(self, document):
        self.inserted_document = document
        document["_id"] = ObjectId()
        return type(
            "InsertResult",
            (),
            {"inserted_id": document["_id"]}
        )()

    def update_one(self, *args, **kwargs):
        return None

    def delete_one(self, *args, **kwargs):
        return None

    def find(self, query):
        return []


# --------------------------------------------------
# TEST FIXTURE
# --------------------------------------------------

@pytest.fixture
def test_environment(monkeypatch, tmp_path):

    user_id = ObjectId()

    current_user = {
        "_id": user_id,
        "email": "test@example.com"
    }

    user_record = {
        "_id": user_id,
        "ml_kem_public_key": b"fake-kem-public-key",
        "encrypted_private_key": {"fake": "encrypted"},
        "encrypted_signing_private_key": {"fake": "signing"},
        "ml_dsa_public_key": b"fake-dsa-public-key",
        "signing_key_version": 1,
        "key_version": 1
    }

    users = FakeCollection(user_record)
    stored_document = FakeCollection()

    monkeypatch.setattr(
        documents,
        "users_collection",
        users
    )

    monkeypatch.setattr(
        documents,
        "documents_collection",
        stored_document
    )

    monkeypatch.setattr(
        documents,
        "UPLOAD_DIR",
        tmp_path / "uploads"
    )

    monkeypatch.setattr(
        documents,
        "TRASH_DIR",
        tmp_path / "trash"
    )

    documents.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    documents.TRASH_DIR.mkdir(parents=True, exist_ok=True)

    app.dependency_overrides[get_current_user] = (
        lambda: current_user
    )

    client = TestClient(app)

    yield {
        "client": client,
        "user": current_user,
        "user_record": user_record,
        "users": users,
        "documents": stored_document,
        "upload_dir": documents.UPLOAD_DIR
    }

    app.dependency_overrides.clear()


# --------------------------------------------------
# TEST 1: UPLOAD AND SIGN DOCUMENT
# --------------------------------------------------

def test_upload_document_creates_signature(
    test_environment,
    monkeypatch
):

    env = test_environment
    original_data = b"Test PDF document"

    signing_key = b"fake-signing-private-key"

    def fake_unlock(encrypted_key, password):
        assert password == "correct-password"
        return signing_key

    def fake_sign(data, private_key):
        assert data == original_data
        assert private_key == signing_key
        return b"valid-signature"

    def fake_encrypt(file_data, recipient_public_key):
        assert file_data == original_data

        return {
            "encrypted_data": b"encrypted-document",
            "encryption_algorithm": "ML-KEM-768 + HKDF-SHA256 + AES-256-GCM",
            "kem_ciphertext": b"fake-kem-ciphertext",
            "salt": b"fake-salt",
            "nonce": b"fake-nonce"
        }

    monkeypatch.setattr(
        documents,
        "unlock_signing_private_key",
        fake_unlock
    )

    monkeypatch.setattr(
        documents,
        "sign_document",
        fake_sign
    )

    monkeypatch.setattr(
        documents,
        "encrypt_document_v3",
        fake_encrypt
    )

    response = env["client"].post(
        "/api/documents/upload",
        files={
            "file": (
                "test.pdf",
                original_data,
                "application/pdf"
            )
        },
        data={
            "vault_password": "correct-password"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["signature_algorithm"] == "ML-DSA-65"
    assert result["signature_status"] == "signed"

    saved_document = env["documents"].inserted_document

    assert saved_document is not None
    assert saved_document["digital_signature"] == b"valid-signature"
    assert saved_document["signature_algorithm"] == "ML-DSA-65"
    assert saved_document["encryption_version"] == 3


# --------------------------------------------------
# TEST 2: REJECT INCORRECT VAULT PASSWORD ON UPLOAD
# --------------------------------------------------

def test_upload_rejects_incorrect_vault_password(
    test_environment,
    monkeypatch
):

    env = test_environment

    def fake_unlock(encrypted_key, password):
        raise ValueError("Incorrect password")

    monkeypatch.setattr(
        documents,
        "unlock_signing_private_key",
        fake_unlock
    )

    response = env["client"].post(
        "/api/documents/upload",
        files={
            "file": (
                "test.pdf",
                b"Test document",
                "application/pdf"
            )
        },
        data={
            "vault_password": "wrong-password"
        }
    )

    assert response.status_code == 401

    assert (
        response.json()["detail"]
        == "Invalid vault password or signing key"
    )

    assert env["documents"].inserted_document is None


# --------------------------------------------------
# HELPER: PREPARE A STORED V3 DOCUMENT
# --------------------------------------------------

def prepare_download_document(env, signature=b"valid-signature"):

    document_id = ObjectId()
    filename = "test-document.enc"

    document = {
        "_id": document_id,
        "owner_id": str(env["user"]["_id"]),
        "filename": filename,
        "original_filename": "test.pdf",
        "encryption_version": 3,
        "kem_ciphertext": b"fake-kem-ciphertext",
        "salt": b"fake-salt",
        "nonce": b"fake-nonce",
        "digital_signature": signature,
        "signature_algorithm": "ML-DSA-65",
        "status": "active"
    }

    env["documents"].record = document

    encrypted_file = env["upload_dir"] / filename
    encrypted_file.write_bytes(b"encrypted-document")

    return str(document_id)


def mock_download_decryption(monkeypatch):

    monkeypatch.setattr(
        documents,
        "unlock_private_key",
        lambda encrypted_key, password: b"fake-kem-private-key"
    )

    monkeypatch.setattr(
        documents,
        "decrypt_document_v3",
        lambda **kwargs: b"Original PDF content"
    )


# --------------------------------------------------
# TEST 3: SUCCESSFUL SIGNATURE VERIFICATION
# --------------------------------------------------

def test_download_accepts_valid_signature(
    test_environment,
    monkeypatch
):

    env = test_environment

    document_id = prepare_download_document(env)

    mock_download_decryption(monkeypatch)

    def fake_verify(data, signature, public_key):
        assert data == b"Original PDF content"
        assert signature == b"valid-signature"
        assert public_key == b"fake-dsa-public-key"
        return True

    monkeypatch.setattr(
        documents,
        "verify_document_signature",
        fake_verify
    )

    response = env["client"].post(
        f"/api/documents/{document_id}/download",
        json={
            "vault_password": "correct-password"
        }
    )

    assert response.status_code == 200
    assert response.content == b"Original PDF content"


# --------------------------------------------------
# TEST 4: REJECT INVALID SIGNATURE
# --------------------------------------------------

def test_download_rejects_invalid_signature(
    test_environment,
    monkeypatch
):

    env = test_environment

    document_id = prepare_download_document(env)

    mock_download_decryption(monkeypatch)

    monkeypatch.setattr(
        documents,
        "verify_document_signature",
        lambda *args: False
    )

    response = env["client"].post(
        f"/api/documents/{document_id}/download",
        json={
            "vault_password": "correct-password"
        }
    )

    assert response.status_code == 422

    assert (
        response.json()["detail"]
        == "Digital signature verification failed. Document may have been modified."
    )


# --------------------------------------------------
# TEST 5: REJECT MISSING SIGNATURE
# --------------------------------------------------

def test_download_rejects_missing_signature(
    test_environment,
    monkeypatch
):

    env = test_environment

    document_id = prepare_download_document(
        env,
        signature=None
    )

    mock_download_decryption(monkeypatch)

    response = env["client"].post(
        f"/api/documents/{document_id}/download",
        json={
            "vault_password": "correct-password"
        }
    )

    assert response.status_code == 422

    assert (
        response.json()["detail"]
        == "Document signature or public verification key is missing"
    )


# --------------------------------------------------
# TEST 6: REJECT INCORRECT VAULT PASSWORD ON DOWNLOAD
# --------------------------------------------------

def test_download_rejects_incorrect_vault_password(
    test_environment,
    monkeypatch
):

    env = test_environment

    document_id = prepare_download_document(env)

    def fake_unlock(encrypted_key, password):
        raise ValueError("Incorrect password")

    monkeypatch.setattr(
        documents,
        "unlock_private_key",
        fake_unlock
    )

    response = env["client"].post(
        f"/api/documents/{document_id}/download",
        json={
            "vault_password": "wrong-password"
        }
    )

    assert response.status_code == 401

    assert (
        response.json()["detail"]
        == "Invalid vault password or encryption key"
    )


# --------------------------------------------------
# PERMANENT DELETION TEST HELPERS
# --------------------------------------------------

def prepare_trash_document(env):
    document_id = ObjectId()
    filename = "permanent-delete-test.enc"

    document = {
        "_id": document_id,
        "owner_id": str(env["user"]["_id"]),
        "filename": filename,
        "original_filename": "test.pdf",
        "status": "deleted",
        "encryption_version": 3
    }

    env["documents"].record = document

    encrypted_file = documents.TRASH_DIR / filename
    encrypted_file.write_bytes(b"encrypted-document")

    return str(document_id), encrypted_file


# --------------------------------------------------
# TEST 7: SUCCESSFUL PERMANENT DELETION
# --------------------------------------------------

def test_permanent_delete_success(
    test_environment,
    monkeypatch
):
    env = test_environment

    document_id, encrypted_file = prepare_trash_document(env)

    def successful_delete(query):
        assert query["_id"] == ObjectId(document_id)
        assert query["owner_id"] == str(env["user"]["_id"])
        assert query["status"] == "deleted"

        env["documents"].record = None

        return type(
            "DeleteResult",
            (),
            {"deleted_count": 1}
        )()

    monkeypatch.setattr(
        env["documents"],
        "delete_one",
        successful_delete
    )

    monkeypatch.setattr(
        documents,
        "log_activity",
        lambda **kwargs: True
    )

    response = env["client"].delete(
        f"/api/documents/trash/{document_id}"
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Document permanently deleted"

    assert env["documents"].record is None
    assert not encrypted_file.exists()

    temporary_files = list(
        documents.TRASH_DIR.glob("*.deleting")
    )
    assert temporary_files == []


# --------------------------------------------------
# TEST 8: DATABASE FAILURE RESTORES ENCRYPTED FILE
# --------------------------------------------------

def test_permanent_delete_database_failure_restores_file(
    test_environment,
    monkeypatch
):
    env = test_environment

    document_id, encrypted_file = prepare_trash_document(env)

    def failed_delete(query):
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(
        env["documents"],
        "delete_one",
        failed_delete
    )

    monkeypatch.setattr(
        documents,
        "log_activity",
        lambda **kwargs: True
    )

    response = env["client"].delete(
        f"/api/documents/trash/{document_id}"
    )

    assert response.status_code == 500

    assert (
        response.json()["detail"]
        == "Could not permanently delete document"
    )

    assert encrypted_file.exists()
    assert encrypted_file.read_bytes() == b"encrypted-document"

    assert env["documents"].record is not None

    temporary_files = list(
        documents.TRASH_DIR.glob("*.deleting")
    )
    assert temporary_files == []


# --------------------------------------------------
# TEST 9: TEMPORARY FILE CLEANUP FAILURE
# --------------------------------------------------

def test_permanent_delete_cleanup_failure(
    test_environment,
    monkeypatch
):
    env = test_environment

    document_id, encrypted_file = prepare_trash_document(env)

    def successful_delete(query):
        env["documents"].record = None

        return type(
            "DeleteResult",
            (),
            {"deleted_count": 1}
        )()

    monkeypatch.setattr(
        env["documents"],
        "delete_one",
        successful_delete
    )

    monkeypatch.setattr(
        documents,
        "log_activity",
        lambda **kwargs: True
    )

    original_unlink = Path.unlink

    def simulated_unlink(path, *args, **kwargs):
        if path.name.endswith(".deleting"):
            raise OSError("Simulated cleanup failure")

        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(
        Path,
        "unlink",
        simulated_unlink
    )

    response = env["client"].delete(
        f"/api/documents/trash/{document_id}"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["message"] == "Document permanently deleted"
    assert "cleanup_warning" in result

    assert env["documents"].record is None

    # The original filename is gone, but the temporary file
    # remains because cleanup was deliberately made to fail.
    assert not encrypted_file.exists()

    temporary_files = list(
        documents.TRASH_DIR.glob("*.deleting")
    )

    assert len(temporary_files) == 1
    assert temporary_files[0].read_bytes() == b"encrypted-document"
