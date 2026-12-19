
import uuid
from pathlib import Path

from bson import ObjectId

from app.database.connection import get_collection
from app.services.encryption import (
    encrypt_file_v1,
    encrypt_file_v2,
    decrypt_file,
)
from app.services.key_migration import migrate_document
from app.services.key_manager import load_master_key
from vault_crypto.key_management.key_generation import generate_master_key


TEST_COLLECTION = "migration_test_documents"
TEST_RUN_ID = uuid.uuid4().hex

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
TRASH_DIR = BASE_DIR / "trash"

TEST_FILES = set()

OLD_KEY_VERSION = "1"
NEW_KEY_VERSION = str(int(OLD_KEY_VERSION) + 1)

OLD_KEY = load_master_key(OLD_KEY_VERSION)
NEW_KEY = generate_master_key()


def get_storage_path(document):
    """Return the storage path for a document."""
    storage_dir = (
        TRASH_DIR
        if document.get("status") == "deleted"
        else UPLOAD_DIR
    )
    return storage_dir / document["filename"]


def create_test_document(
    plaintext: bytes,
    encryption_version: int,
    key_version: str = None,
    deleted: bool = False,
):
    """Create a test document belonging only to this test run."""

    document_id = ObjectId()
    filename = f"test_{uuid.uuid4().hex}.enc"

    storage_dir = TRASH_DIR if deleted else UPLOAD_DIR
    storage_dir.mkdir(parents=True, exist_ok=True)

    file_path = storage_dir / filename

    if encryption_version == 1:
        encrypted = encrypt_file_v1(plaintext)
    else:
        master_key = load_master_key(key_version)
        encrypted = encrypt_file_v2(
            plaintext,
            master_key=master_key,
        )

    file_path.write_bytes(encrypted["encrypted_data"])
    TEST_FILES.add(file_path)

    document = {
        "_id": document_id,
        "filename": filename,
        "nonce": encrypted["nonce"],
        "encryption_version": encryption_version,
        "status": "deleted" if deleted else "active",
        "test_run_id": TEST_RUN_ID,
    }

    if encryption_version == 2:
        document["salt"] = encrypted["salt"]
        document["key_version"] = key_version

    get_collection(TEST_COLLECTION).insert_one(document)

    return document, plaintext


def verify_migrated_document(document_id, expected_plaintext):
    """Verify migrated metadata and decrypt the new ciphertext."""

    document = get_collection(TEST_COLLECTION).find_one(
        {
            "_id": document_id,
            "test_run_id": TEST_RUN_ID,
        }
    )

    assert document is not None
    assert document["encryption_version"] == 2
    assert document["key_version"] == NEW_KEY_VERSION

    file_path = get_storage_path(document)

    assert file_path.is_file()

    # Track the new ciphertext too, so cleanup can remove it.
    TEST_FILES.add(file_path)

    decrypted = decrypt_file(
        nonce=document["nonce"],
        encrypted_data=file_path.read_bytes(),
        encryption_version=2,
        salt=document["salt"],
        master_key=NEW_KEY,
    )

    assert decrypted == expected_plaintext


def test_v1_to_v2_migration():
    plaintext = b"V1 migration test document"

    document, original = create_test_document(
        plaintext,
        encryption_version=1,
    )

    result = migrate_document(
        document=document,
        new_key=NEW_KEY,
        new_key_version=NEW_KEY_VERSION,
        collection_name=TEST_COLLECTION,
    )

    assert result is True
    verify_migrated_document(document["_id"], original)

    print("V1 to V2 migration: PASSED")


def test_v2_to_v2_migration():
    plaintext = b"V2 key rotation test document"

    document, original = create_test_document(
        plaintext,
        encryption_version=2,
        key_version=OLD_KEY_VERSION,
    )

    result = migrate_document(
        document=document,
        new_key=NEW_KEY,
        new_key_version=NEW_KEY_VERSION,
        collection_name=TEST_COLLECTION,
    )

    assert result is True
    verify_migrated_document(document["_id"], original)

    print("V2 to V2 migration: PASSED")


def test_deleted_document_migration():
    plaintext = b"Deleted document migration test"

    document, original = create_test_document(
        plaintext,
        encryption_version=2,
        key_version=OLD_KEY_VERSION,
        deleted=True,
    )

    result = migrate_document(
        document=document,
        new_key=NEW_KEY,
        new_key_version=NEW_KEY_VERSION,
        collection_name=TEST_COLLECTION,
    )

    assert result is True
    verify_migrated_document(document["_id"], original)

    print("Deleted document migration: PASSED")


def test_key_version_collision():
    """Reject migration when source and destination versions match."""

    plaintext = b"Key version collision test"

    document, _ = create_test_document(
        plaintext,
        encryption_version=2,
        key_version=OLD_KEY_VERSION,
    )

    try:
        migrate_document(
            document=document,
            new_key=NEW_KEY,
            new_key_version=OLD_KEY_VERSION,
            collection_name=TEST_COLLECTION,
        )

        raise AssertionError(
            "Expected key-version collision to be rejected"
        )

    except ValueError as error:
        assert "version" in str(error).lower()

    print("Key version collision protection: PASSED")

def cleanup():
    """Remove only records and files belonging to this test run."""

    try:
        collection = get_collection(TEST_COLLECTION)

        # Discover any current filenames belonging to this test run.
        documents = list(
            collection.find({"test_run_id": TEST_RUN_ID})
        )

        for document in documents:
            try:
                TEST_FILES.add(get_storage_path(document))
            except (KeyError, TypeError):
                print("Warning: Could not identify a test file path")

        # Delete only this run's records.
        collection.delete_many({"test_run_id": TEST_RUN_ID})

    except Exception as error:
        print(f"Warning: Database cleanup failed: {error}")

    # Remove only explicitly tracked test files.
    for file_path in TEST_FILES:
        try:
            if file_path.exists():
                file_path.unlink()
        except OSError as error:
            print(f"Warning: Could not remove {file_path}: {error}")

    print("Test cleanup completed")


if __name__ == "__main__":
    try:
        print("Starting isolated migration tests...")

        test_v1_to_v2_migration()
        test_v2_to_v2_migration()
        test_deleted_document_migration()
        test_key_version_collision()

        print("\nAll migration tests passed!")

    finally:
        cleanup()
