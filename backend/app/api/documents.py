
import uuid
import shutil
import mimetypes

from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import quote

from bson import ObjectId
from bson.errors import InvalidId

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form,
)
from fastapi.responses import Response
from pydantic import BaseModel, Field
from cryptography.exceptions import InvalidTag

from app.api.security import get_current_user
from app.database.connection import database

from app.services.encryption import decrypt_file
from app.services.key_manager import load_master_key

from app.services.hybrid_document_encryption import (
    encrypt_document_v3,
    decrypt_document_v3,
)

from app.services.user_key_manager import (
    unlock_private_key,
    unlock_signing_private_key,
)

from vault_crypto.post_quantum.ml_dsa import (
    sign_document,
    verify_document_signature,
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
        # Retrieve the user's complete key record.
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

        # Retrieve the ML-KEM public key.
        kem_public_key = user_record.get("ml_kem_public_key")

        if not isinstance(kem_public_key, (bytes, bytearray)):
            raise HTTPException(
                status_code=400,
                detail="User encryption key is not configured"
            )

        # Unlock the ML-DSA private signing key using vault password.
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

        # Sign the original document bytes.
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

        # Encrypt document using V3 hybrid encryption.
        encryption_result = encrypt_document_v3(
            file_data=file_data,
            recipient_public_key=bytes(kem_public_key)
        )

        # Save encrypted document.
        with file_path.open("wb") as destination:
            destination.write(
                encryption_result["encrypted_data"]
            )

        # Store encryption and signature metadata in MongoDB.
        document = {
            "title": original_filename,
            "filename": stored_filename,
            "original_filename": original_filename,
            "file_type": file_extension,
            "file_size": len(file_data),
            "owner_id": str(current_user["_id"]),

            # V3 encryption metadata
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

            # ML-DSA digital signature metadata
            "digital_signature": digital_signature,
            "signature_algorithm": "ML-DSA-65",
            "signing_key_version": user_record.get(
                "signing_key_version",
                1
            ),
            "signed_at": datetime.now(timezone.utc),

            "status": "active",
            "created_at": datetime.now(timezone.utc)
        }

        result = documents_collection.insert_one(document)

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

    source_path = UPLOAD_DIR / document["filename"]
    trash_path = TRASH_DIR / document["filename"]

    if not source_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Encrypted file not found in uploads"
        )

    try:
        shutil.move(str(source_path), str(trash_path))

        documents_collection.update_one(
            {"_id": object_id},
            {
                "$set": {
                    "status": "deleted",
                    "deleted_at": datetime.now(timezone.utc)
                }
            }
        )

    except Exception:
        if trash_path.exists() and not source_path.exists():
            shutil.move(str(trash_path), str(source_path))

        raise HTTPException(
            status_code=500,
            detail="Could not move document to Recycle Bin"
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

    trash_path = TRASH_DIR / document["filename"]
    upload_path = UPLOAD_DIR / document["filename"]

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

        documents_collection.update_one(
            {"_id": object_id},
            {
                "$set": {"status": "active"},
                "$unset": {"deleted_at": ""}
            }
        )

    except Exception:
        if upload_path.exists() and not trash_path.exists():
            shutil.move(str(upload_path), str(trash_path))

        raise HTTPException(
            status_code=500,
            detail="Could not restore document"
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

    trash_path = TRASH_DIR / document["filename"]

    if trash_path.exists():
        trash_path.unlink()

    documents_collection.delete_one({
        "_id": object_id,
        "owner_id": str(current_user["_id"]),
        "status": "deleted"
    })

    return {
        "message": "Document permanently deleted"
    }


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

    file_path = UPLOAD_DIR / document["filename"]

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

    file_path = UPLOAD_DIR / document["filename"]

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Encrypted file not found"
        )

    # Retrieve the user's protected private keys and public signing key.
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

    # Unlock ML-KEM private key using vault password.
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

    # Decrypt the V3 document.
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

    # Require a stored ML-DSA signature.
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

    # Verify signature against the decrypted original document.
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

    return create_download_response(
        original_data,
        original_filename
    )
