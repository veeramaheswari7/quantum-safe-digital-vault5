
import mimetypes
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from bson import ObjectId
from bson.errors import InvalidId
from cryptography.exceptions import InvalidTag
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from fastapi.responses import Response
from pydantic import BaseModel, Field
from vault_crypto.post_quantum.ml_dsa import (
    sign_document,
    verify_document_signature,
)

from app.api.security import get_current_user
from app.database.connection import database
from app.services.activity_logger import log_activity
from app.services.encryption import decrypt_file
from app.services.hybrid_document_encryption import (
    decrypt_document_v3,
    encrypt_document_v3,
)
from app.services.key_manager import load_master_key
from app.services.user_key_manager import (
    unlock_private_key,
    unlock_signing_private_key,
)

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

router = APIRouter(
    prefix="/api/documents",
    tags=["Documents"]
)

documents_collection = database["documents"]
users_collection = database["users"]

BACKEND_DIR = Path(__file__).resolve().parents[2]

UPLOAD_DIR = BACKEND_DIR / "uploads"
TRASH_DIR = BACKEND_DIR / "trash"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
TRASH_DIR.mkdir(parents=True, exist_ok=True)


def get_safe_storage_path(directory: Path, filename: str) -> Path:
    """
    Resolve a stored filename inside its designated storage directory.
    Reject path traversal, Windows alternate data stream syntax, control
    characters, and paths that resolve outside the storage directory.
    """
    if (
        not isinstance(filename, str)
        or not filename
        or filename in {".", ".."}
        or Path(filename).name != filename
        or "/" in filename
        or "\\" in filename
        or ":" in filename
        or any(ord(character) < 32 for character in filename)
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid stored document filename"
        )

    try:
        safe_directory = directory.resolve()
        safe_path = (safe_directory / filename).resolve()

        if safe_path.parent != safe_directory:
            raise HTTPException(
                status_code=400,
                detail="Invalid document file path"
            )

        return safe_path

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Could not resolve document file path"
        ) from None

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".png",
    ".jpg",
    ".jpeg"
}

MAX_FILE_SIZE = 10 * 1024 * 1024


# --------------------------------------------------
# REQUEST SCHEMA
# --------------------------------------------------

class DocumentDownloadRequest(BaseModel):
    vault_password: str = Field(min_length=1, max_length=256)


# --------------------------------------------------
# COMMON DOWNLOAD RESPONSE
# --------------------------------------------------

def create_download_response(
    original_data: bytes,
    original_filename: str
):
    content_type = (
        mimetypes.guess_type(original_filename)[0]
        or "application/octet-stream"
    )

    return Response(
        content=original_data,
        media_type=content_type,
        headers={
            "Content-Disposition": (
                f"attachment; filename*=UTF-8''{quote(original_filename)}"
            )
        }
    )


# --------------------------------------------------
# UPLOAD DOCUMENT - VERSION 3
# ML-KEM-768 + HKDF-SHA256 + AES-256-GCM
# ML-DSA-65 DIGITAL SIGNATURE
# --------------------------------------------------

@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    vault_password: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    original_filename = Path(file.filename or "").name
    file_extension = Path(original_filename).suffix.lower()

    if file_extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type"
        )

    file_data = await file.read(MAX_FILE_SIZE + 1)

    if len(file_data) > MAX_FILE_SIZE:
        await file.close()

        raise HTTPException(
            status_code=413,
            detail="File exceeds the 10 MB limit"
        )

    stored_filename = f"{uuid.uuid4().hex}.enc"
    file_path = UPLOAD_DIR / stored_filename

    try:
        user_record = users_collection.find_one(
            {"_id": current_user["_id"]},
            {
                "ml_kem_public_key": 1,
                "encrypted_signing_private_key": 1,
                "signing_key_version": 1,
                "key_version": 1
            }
        )

        if not user_record:
            raise HTTPException(
                status_code=401,
                detail="User account not found"
            )

        kem_public_key = user_record.get("ml_kem_public_key")

        if not isinstance(kem_public_key, (bytes, bytearray)):
            raise HTTPException(
                status_code=400,
                detail="User encryption key is not configured"
            )

        try:
            encrypted_signing_key = user_record.get(
                "encrypted_signing_private_key"
            )

            if not encrypted_signing_key:
                raise ValueError("Signing key is missing")

            signing_private_key = unlock_signing_private_key(
                encrypted_signing_key,
                vault_password
            )

        except Exception:
            raise HTTPException(
                status_code=401,
                detail="Invalid vault password or signing key"
            ) from None

        try:
            digital_signature = sign_document(
                file_data,
                signing_private_key
            )

        except Exception:
            raise HTTPException(
                status_code=500,
                detail="Could not digitally sign document"
            ) from None

        encryption_result = encrypt_document_v3(
            file_data=file_data,
            recipient_public_key=bytes(kem_public_key)
        )

        with file_path.open("wb") as destination:
            destination.write(
                encryption_result["encrypted_data"]
            )

        document = {
            "title": original_filename,
            "filename": stored_filename,
            "original_filename": original_filename,
            "file_type": file_extension,
            "file_size": len(file_data),
            "owner_id": str(current_user["_id"]),

            "encryption_version": 3,
            "encryption_algorithm": (
                encryption_result["encryption_algorithm"]
            ),
            "kem_ciphertext": (
                encryption_result["kem_ciphertext"]
            ),
            "salt": encryption_result["salt"],
            "nonce": encryption_result["nonce"],
            "key_version": user_record.get("key_version", 1),

            "digital_signature": digital_signature,
            "signature_algorithm": "ML-DSA-65",
            "signing_key_version": user_record.get(
                "signing_key_version",
                1
            ),
            "signed_at": datetime.now(UTC),

            "status": "active",
            "created_at": datetime.now(UTC)
        }

        result = documents_collection.insert_one(document)

        # ACTIVITY LOG: SUCCESSFUL UPLOAD
        log_activity(
            user_id=current_user["_id"],
            event="document.uploaded",
            category="documents",
            details={
                "document_id": str(result.inserted_id),
                "filename": original_filename,
                "file_type": file_extension,
                "encryption_version": 3,
                "encryption_algorithm": encryption_result["encryption_algorithm"],
                "signature_algorithm": "ML-DSA-65",
                "key_version": user_record.get("key_version", 1),
                "signing_key_version": user_record.get("signing_key_version", 1)
            }
        )

        return {
            "message": "Document encrypted and digitally signed successfully",
            "document_id": str(result.inserted_id),
            "filename": original_filename,
            "encryption": encryption_result["encryption_algorithm"],
            "encryption_version": 3,
            "signature_algorithm": "ML-DSA-65",
            "signature_status": "signed"
        }

    except HTTPException:
        if file_path.exists():
            file_path.unlink()
        raise

    except Exception:
        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="Could not encrypt, sign and upload document"
        ) from None

    finally:
        await file.close()


# --------------------------------------------------
# VIEW ACTIVE DOCUMENTS
# --------------------------------------------------

@router.get("/")
def get_my_documents(
    current_user: dict = Depends(get_current_user)
):
    documents = list(
        documents_collection.find({
            "owner_id": str(current_user["_id"]),
            "status": {"$ne": "deleted"}
        })
    )

    for document in documents:
        document["_id"] = str(document["_id"])

        document.pop("nonce", None)
        document.pop("salt", None)
        document.pop("kem_ciphertext", None)
        document.pop("digital_signature", None)

    return documents


# --------------------------------------------------
# VIEW RECYCLE BIN
# --------------------------------------------------

@router.get("/trash")
def get_deleted_documents(
    current_user: dict = Depends(get_current_user)
):
    documents = list(
        documents_collection.find({
            "owner_id": str(current_user["_id"]),
            "status": "deleted"
        })
    )

    for document in documents:
        document["_id"] = str(document["_id"])

        document.pop("nonce", None)
        document.pop("salt", None)
        document.pop("kem_ciphertext", None)
        document.pop("digital_signature", None)

    return documents


# --------------------------------------------------
# MOVE DOCUMENT TO RECYCLE BIN
# --------------------------------------------------

@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    current_user: dict = Depends(get_current_user)
):
    try:
        object_id = ObjectId(document_id)
    except InvalidId:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID"
        )

    document = documents_collection.find_one({
        "_id": object_id,
        "owner_id": str(current_user["_id"]),
        "status": {"$ne": "deleted"}
    })

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )
    source_path = get_safe_storage_path(
        UPLOAD_DIR,
        document.get("filename")
    )
    trash_path = get_safe_storage_path(
        TRASH_DIR,
        document.get("filename")
    )

    if not source_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Encrypted file not found in uploads"
        )

    if trash_path.exists():
        raise HTTPException(
            status_code=409,
            detail="A file with this stored name already exists in Recycle Bin"
        )

    try:
        shutil.move(str(source_path), str(trash_path))

        update_result = documents_collection.update_one(
            {
                "_id": object_id,
                "owner_id": str(current_user["_id"]),
                "status": {"$ne": "deleted"}
            },
            {
                "$set": {
                    "status": "deleted",
                    "deleted_at": datetime.now(UTC)
                }
            }
        )

        if update_result.modified_count != 1:
            raise RuntimeError("Document status was not updated")

    except Exception:
        rollback_failed = False

        # Restore the encrypted file if the database update failed.
        if trash_path.exists() and not source_path.exists():
            try:
                shutil.move(str(trash_path), str(source_path))
            except OSError:
                rollback_failed = True

        if rollback_failed:
            raise HTTPException(
                status_code=500,
                detail=(
                    "Moving the document to Recycle Bin failed, and "
                    "the encrypted file could not be restored. "
                    "Manual recovery is required."
                )
            ) from None

        raise HTTPException(
            status_code=500,
            detail="Could not move document to Recycle Bin"
        ) from None

    # ACTIVITY LOG: DOCUMENT TRASHED
    log_activity(
        user_id=current_user["_id"],
        event="document.trashed",
        category="documents",
        details={
            "document_id": str(object_id),
            "filename": document.get("original_filename", "unknown")
        }
    )

    return {
        "message": "Document moved to Recycle Bin successfully"
    }


# --------------------------------------------------
# RESTORE DOCUMENT
# --------------------------------------------------

@router.post("/{document_id}/restore")
def restore_document(
    document_id: str,
    current_user: dict = Depends(get_current_user)
):
    try:
        object_id = ObjectId(document_id)
    except InvalidId:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID"
        )

    document = documents_collection.find_one({
        "_id": object_id,
        "owner_id": str(current_user["_id"]),
        "status": "deleted"
    })

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Deleted document not found"
        )
    trash_path = get_safe_storage_path(
        TRASH_DIR,
        document.get("filename")
    )
    upload_path = get_safe_storage_path(
        UPLOAD_DIR,
        document.get("filename")
    )
    if not trash_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Encrypted file not found in trash"
        )

    if upload_path.exists():
        raise HTTPException(
            status_code=409,
            detail="A file with this stored name already exists"
        )

    try:
        shutil.move(str(trash_path), str(upload_path))

        update_result = documents_collection.update_one(
            {
                "_id": object_id,
                "owner_id": str(current_user["_id"]),
                "status": "deleted"
            },
            {
                "$set": {"status": "active"},
                "$unset": {"deleted_at": ""}
            }
        )

        if update_result.modified_count != 1:
            raise RuntimeError("Document status was not updated")

    except Exception:
        rollback_failed = False

        # Return the encrypted file to the Recycle Bin if the database
        # status update failed after the file was moved.
        if upload_path.exists() and not trash_path.exists():
            try:
                shutil.move(str(upload_path), str(trash_path))
            except OSError:
                rollback_failed = True

        if rollback_failed:
            raise HTTPException(
                status_code=500,
                detail=(
                    "Restoring the document failed, and the encrypted "
                    "file could not be returned to Recycle Bin. "
                    "Manual recovery is required."
                )
            ) from None

        raise HTTPException(
            status_code=500,
            detail="Could not restore document"
        ) from None

    # ACTIVITY LOG: DOCUMENT RESTORED
    log_activity(
        user_id=current_user["_id"],
        event="document.restored",
        category="documents",
        details={
            "document_id": str(object_id),
            "filename": document.get("original_filename", "unknown")
        }
    )

    return {
        "message": "Document restored successfully"
    }


# --------------------------------------------------
# PERMANENTLY DELETE DOCUMENT FROM RECYCLE BIN
# --------------------------------------------------


@router.delete("/trash/{document_id}")
def permanently_delete_document(
    document_id: str,
    current_user: dict = Depends(get_current_user)
):
    # 1. Validate document ID.
    try:
        object_id = ObjectId(document_id)
    except InvalidId:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID"
        ) from None

    owner_id = str(current_user["_id"])

    # 2. Find the deleted document belonging to this user.
    document = documents_collection.find_one({
        "_id": object_id,
        "owner_id": owner_id,
        "status": "deleted"
    })

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Deleted document not found"
        )

    # 3. Validate the stored filename and resolve its path.
    filename = document.get("filename")

    if not isinstance(filename, str) or not filename:
        raise HTTPException(
            status_code=500,
            detail="Invalid stored document filename"
        )

    trash_path = get_safe_storage_path(
        TRASH_DIR,
        filename
    )
    trash_directory = TRASH_DIR.resolve()

    # 4. Prepare a temporary filename in the same directory.
    temporary_path = trash_path.with_name(
        f".{trash_path.name}.{uuid.uuid4().hex}.deleting"
    )
    if not trash_path.is_file():
        raise HTTPException(
        status_code=404,
        detail="Encrypted file not found in trash; document record was not deleted"
    )

    file_moved = False

    try:
        # 5. Temporarily move the encrypted file.
        if trash_path.exists():
            if not trash_path.is_file():
                raise RuntimeError("Stored document is not a regular file")

            temporary_path = temporary_path.resolve()

            if temporary_path.parent != trash_directory:
                raise RuntimeError("Invalid temporary file path")

            trash_path.rename(temporary_path)
            file_moved = True

        # 6. Delete the database record only if it still
        # belongs to this user and is still in the trash.
        delete_result = documents_collection.delete_one({
            "_id": object_id,
            "owner_id": owner_id,
            "status": "deleted"
        })

        if delete_result.deleted_count != 1:
            raise RuntimeError(
                "Document record could not be deleted"
            )

    except Exception:
        # 7. Roll back the file move if database deletion fails.
        if file_moved:
            try:
                temporary_path.rename(trash_path)
            except OSError:
                raise HTTPException(
                    status_code=500,
                    detail=(
                        "Deletion failed and file restoration failed. "
                        "Manual recovery is required."
                    )
                ) from None

        raise HTTPException(
            status_code=500,
            detail="Could not permanently delete document"
        ) from None

    # 8. Database deletion succeeded.
    # Remove the temporary encrypted file.
    cleanup_warning = None

    if file_moved:
        try:
            temporary_path.unlink()
        except OSError:
            cleanup_warning = (
                "Document record was deleted, but temporary file "
                "cleanup requires attention."
            )

    # 9. Log successful permanent deletion.
    log_activity(
        user_id=current_user["_id"],
        event="document.permanently_deleted",
        category="documents",
        details={
            "document_id": str(object_id),
            "filename": document.get(
                "original_filename",
                "unknown"
            )
        }
    )

    response = {
        "message": "Document permanently deleted"
    }

    if cleanup_warning:
        response["cleanup_warning"] = cleanup_warning

    return response


# --------------------------------------------------
# DOWNLOAD V1 AND V2 DOCUMENTS
# --------------------------------------------------

@router.get("/{document_id}/download")
def download_legacy_document(
    document_id: str,
    current_user: dict = Depends(get_current_user)
):
    try:
        object_id = ObjectId(document_id)
    except InvalidId:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID"
        )

    document = documents_collection.find_one({
        "_id": object_id,
        "owner_id": str(current_user["_id"]),
        "status": {"$ne": "deleted"}
    })

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    encryption_version = document.get(
        "encryption_version",
        1
    )

    if encryption_version == 3:
        raise HTTPException(
            status_code=405,
            detail="V3 documents require vault-password-protected POST download"
        )
    file_path = get_safe_storage_path(
        UPLOAD_DIR,
        document.get("filename")
    )
    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Encrypted file not found"
        )

    if not document.get("nonce"):
        raise HTTPException(
            status_code=400,
            detail="Document encryption metadata is missing"
        )

    try:
        encrypted_data = file_path.read_bytes()

        if encryption_version == 2:
            key_version = str(
                document.get("key_version", "1")
            )

            master_key = load_master_key(key_version)

        elif encryption_version == 1:
            master_key = None

        else:
            raise ValueError("Unsupported encryption version")

        original_data = decrypt_file(
            nonce=document["nonce"],
            encrypted_data=encrypted_data,
            encryption_version=encryption_version,
            salt=document.get("salt"),
            master_key=master_key
        )

    except InvalidTag:
        raise HTTPException(
            status_code=500,
            detail="Document integrity verification failed"
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not decrypt document"
        ) from None

    original_filename = document.get(
        "original_filename",
        "download"
    )

    # ACTIVITY LOG: SUCCESSFUL V1/V2 DOWNLOAD
    log_activity(
        user_id=current_user["_id"],
        event="document.downloaded",
        category="documents",
        details={
            "document_id": str(object_id),
            "filename": original_filename,
            "encryption_version": encryption_version
        }
    )

    return create_download_response(
        original_data,
        original_filename
    )


# --------------------------------------------------
# DOWNLOAD V3 DOCUMENT
# VAULT PASSWORD + ML-KEM + ML-DSA VERIFICATION
# --------------------------------------------------

@router.post("/{document_id}/download")
def download_v3_document(
    document_id: str,
    request: DocumentDownloadRequest,
    current_user: dict = Depends(get_current_user)
):
    try:
        object_id = ObjectId(document_id)
    except InvalidId:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID"
        )

    document = documents_collection.find_one({
        "_id": object_id,
        "owner_id": str(current_user["_id"]),
        "status": {"$ne": "deleted"}
    })

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    if document.get("encryption_version") != 3:
        raise HTTPException(
            status_code=400,
            detail="This endpoint supports V3 documents only"
        )
    file_path = get_safe_storage_path(
        UPLOAD_DIR,
        document.get("filename")
    )
    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Encrypted file not found"
        )

    user_record = users_collection.find_one(
        {"_id": current_user["_id"]},
        {
            "encrypted_private_key": 1,
            "ml_dsa_public_key": 1
        }
    )

    if not user_record:
        raise HTTPException(
            status_code=401,
            detail="User authentication failed"
        )

    try:
        encrypted_private_key = user_record.get(
            "encrypted_private_key"
        )

        if not encrypted_private_key:
            raise ValueError("Encryption private key is missing")

        private_key = unlock_private_key(
            encrypted_private_key,
            request.vault_password
        )

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid vault password or encryption key"
        ) from None

    try:
        encrypted_data = file_path.read_bytes()

        original_data = decrypt_document_v3(
            encrypted_data=encrypted_data,
            kem_ciphertext=bytes(document["kem_ciphertext"]),
            salt=bytes(document["salt"]),
            nonce=bytes(document["nonce"]),
            recipient_private_key=private_key
        )

    except InvalidTag:
        raise HTTPException(
            status_code=500,
            detail="Document encryption integrity verification failed"
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not decrypt V3 document"
        ) from None

    digital_signature = document.get("digital_signature")
    dsa_public_key = user_record.get("ml_dsa_public_key")

    if not digital_signature or not dsa_public_key:
        raise HTTPException(
            status_code=422,
            detail="Document signature or public verification key is missing"
        )

    if document.get("signature_algorithm") != "ML-DSA-65":
        raise HTTPException(
            status_code=422,
            detail="Unsupported document signature algorithm"
        )

    try:
        signature_is_valid = verify_document_signature(
            original_data,
            bytes(digital_signature),
            bytes(dsa_public_key)
        )

    except Exception:
        signature_is_valid = False

    if not signature_is_valid:
        raise HTTPException(
            status_code=422,
            detail="Digital signature verification failed. Document may have been modified."
        )

    original_filename = document.get(
        "original_filename",
        "download"
    )

    # ACTIVITY LOG: SUCCESSFUL V3 DOWNLOAD
    # This runs only after decryption and signature verification.
    log_activity(
        user_id=current_user["_id"],
        event="document.downloaded",
        category="documents",
        details={
            "document_id": str(object_id),
            "filename": original_filename,
            "encryption_version": 3
        }
    )

    return create_download_response(
        original_data,
        original_filename
    )
