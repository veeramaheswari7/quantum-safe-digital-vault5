
import os
import uuid
import shutil
import mimetypes

from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import quote

from bson import ObjectId
from bson.errors import InvalidId

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import Response
from cryptography.exceptions import InvalidTag

from app.api.security import get_current_user
from app.database.connection import database

from app.services.encryption import encrypt_file_v2, decrypt_file
from app.services.key_manager import (
    get_current_key_version,
    get_current_master_key,
    load_master_key
)


router = APIRouter(
    prefix="/api/documents",
    tags=["Documents"]
)

documents_collection = database["documents"]

BACKEND_DIR = Path(__file__).resolve().parents[2]

UPLOAD_DIR = BACKEND_DIR / "uploads"
TRASH_DIR = BACKEND_DIR / "trash"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
TRASH_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg"}
MAX_FILE_SIZE = 10 * 1024 * 1024


# --------------------------------------------------
# UPLOAD DOCUMENT - VERSION 2 (HKDF + AES-256-GCM)
# --------------------------------------------------

@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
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
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 10 MB limit"
        )

    stored_filename = f"{uuid.uuid4().hex}.enc"
    file_path = UPLOAD_DIR / stored_filename

    try:
        # Get the currently active master key and its version.
        current_key_version = get_current_key_version()
        current_master_key = get_current_master_key()

        # Encrypt using the active master key.
        encryption_result = encrypt_file_v2(
            file_data,
            master_key=current_master_key
        )

        with file_path.open("wb") as destination:
            destination.write(encryption_result["encrypted_data"])

        document = {
            "title": original_filename,
            "filename": stored_filename,
            "original_filename": original_filename,
            "file_type": file_extension,
            "file_size": len(file_data),
            "owner_id": str(current_user["_id"]),

            # Encryption metadata
            "nonce": encryption_result["nonce"],
            "salt": encryption_result["salt"],
            "encryption_version": encryption_result["encryption_version"],
            "encryption_algorithm": encryption_result["encryption_algorithm"],

            # Master key version tracking
            "key_version": current_key_version,

            "status": "active",
            "created_at": datetime.now(timezone.utc)
        }

        result = documents_collection.insert_one(document)

        return {
            "message": "Document uploaded and encrypted successfully",
            "document_id": str(result.inserted_id),
            "filename": original_filename,
            "encryption": encryption_result["encryption_algorithm"],
            "encryption_version": encryption_result["encryption_version"],
            "key_version": current_key_version
        }

    except Exception:
        if file_path.exists():
            file_path.unlink()
        raise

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
# DOWNLOAD ACTIVE DOCUMENT
# --------------------------------------------------

@router.get("/{document_id}/download")
def download_document(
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

    file_path = UPLOAD_DIR / document["filename"]

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Encrypted file not found"
        )

    if not document.get("nonce"):
        raise HTTPException(
            status_code=400,
            detail="This document is not stored in encrypted format"
        )

    try:
        encrypted_data = file_path.read_bytes()

        encryption_version = document.get("encryption_version", 1)

        # Version-aware master key selection.
        if encryption_version == 2:
            key_version = str(document.get("key_version", "1"))
            master_key = load_master_key(key_version)
        else:
            master_key = None

        # Decrypt the document.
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
        )

    original_filename = document.get(
        "original_filename",
        "download"
    )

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
