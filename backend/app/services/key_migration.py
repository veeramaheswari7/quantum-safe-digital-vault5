
import os
import uuid
import logging

from pathlib import Path

from app.database.connection import get_database
from app.services.encryption import encrypt_file_v2, decrypt_file

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]

UPLOAD_DIR = BASE_DIR / "uploads"
TRASH_DIR = BASE_DIR / "trash"


def migrate_document(
    document: dict,
    old_key: bytes,
    new_key: bytes,
    old_key_version: str,
    new_key_version: str
) -> bool:
    """
    Safely migrate one V2 encrypted document
    from an old master key to a new master key.

    Preserves encrypted files whenever MongoDB's
    update status cannot be confirmed.
    """

    if not isinstance(old_key, bytes) or len(old_key) != 32:
        raise ValueError("Old master key must be exactly 32 bytes")

    if not isinstance(new_key, bytes) or len(new_key) != 32:
        raise ValueError("New master key must be exactly 32 bytes")

    if old_key == new_key:
        raise ValueError("Old and new master keys must differ")

    if (
        not isinstance(old_key_version, str)
        or not old_key_version.isdigit()
        or not isinstance(new_key_version, str)
        or not new_key_version.isdigit()
    ):
        raise ValueError("Key versions must be numeric strings")

    if old_key_version == new_key_version:
        raise ValueError("Key versions must differ")

    document_id = document["_id"]
    old_filename = document["filename"]

    if (
        not isinstance(old_filename, str)
        or not old_filename
        or Path(old_filename).name != old_filename
    ):
        logger.error("Invalid filename for document %s", document_id)
        return False

    if document.get("encryption_version", 1) != 2:
        logger.info("Skipping non-V2 document %s", document_id)
        return False

    document_key_version = str(
        document.get("key_version", old_key_version)
    )

    if document_key_version != old_key_version:
        logger.info(
            "Skipping document %s: key version mismatch",
            document_id
        )
        return False

    status = document.get("status", "active")

    if status not in ("active", "deleted"):
        logger.warning("Invalid document status: %s", document_id)
        return False

    storage_dir = TRASH_DIR if status == "deleted" else UPLOAD_DIR
    old_path = storage_dir / old_filename

    if not old_path.is_file():
        logger.error("Encrypted file missing: %s", document_id)
        return False

    if not document.get("nonce") or not document.get("salt"):
        logger.error("Encryption metadata missing: %s", document_id)
        return False

    new_filename = f"{uuid.uuid4().hex}.enc"
    new_path = storage_dir / new_filename
    temp_path = storage_dir / f".{new_filename}.tmp"

    db = None
    metadata_updated = False

    try:
        encrypted_data = old_path.read_bytes()

        plaintext = decrypt_file(
            nonce=document["nonce"],
            encrypted_data=encrypted_data,
            encryption_version=2,
            salt=document["salt"],
            master_key=old_key
        )

        encrypted_result = encrypt_file_v2(
            plaintext,
            master_key=new_key
        )

        verified_plaintext = decrypt_file(
            nonce=encrypted_result["nonce"],
            encrypted_data=encrypted_result["encrypted_data"],
            encryption_version=2,
            salt=encrypted_result["salt"],
            master_key=new_key
        )

        if verified_plaintext != plaintext:
            raise ValueError("Migration verification failed")

        with open(temp_path, "xb") as temp_file:
            temp_file.write(encrypted_result["encrypted_data"])
            temp_file.flush()
            os.fsync(temp_file.fileno())

        os.replace(temp_path, new_path)

        db = get_database()

        result = db["documents"].update_one(
            {
                "_id": document_id,
                "filename": old_filename,
                "status": status,
                "encryption_version": 2,
                "nonce": document["nonce"],
                "salt": document["salt"],
                "$or": [
                    {"key_version": old_key_version},
                    {"key_version": {"$exists": False}}
                ]
            },
            {
                "$set": {
                    "filename": new_filename,
                    "nonce": encrypted_result["nonce"],
                    "salt": encrypted_result["salt"],
                    "encryption_version": 2,
                    "encryption_algorithm": encrypted_result[
                        "encryption_algorithm"
                    ],
                    "key_version": new_key_version
                }
            }
        )

        if result.matched_count != 1:
            raise RuntimeError("Document metadata update failed")

        metadata_updated = True

        try:
            old_path.unlink()
        except OSError:
            logger.exception(
                "New ciphertext is active, but old file cleanup failed: %s",
                document_id
            )

        logger.info(
            "Migrated document %s from version %s to %s",
            document_id,
            old_key_version,
            new_key_version
        )

        return True

    except Exception:
        logger.exception(
            "Migration failed for document %s",
            document_id
        )

        # Check MongoDB before deleting the new encrypted file.
        # If the database cannot be reached, preserve the file.
        try:
            if temp_path.exists():
                temp_path.unlink()

            if new_path.exists() and not metadata_updated:

                if db is None:
                    logger.warning(
                        "Database state unknown. Preserving new file: %s",
                        new_path
                    )
                    return False

                current_document = db["documents"].find_one(
                    {"_id": document_id},
                    {"filename": 1}
                )

                if current_document is None:
                    logger.warning(
                        "Document state unknown. Preserving new file: %s",
                        new_path
                    )
                    return False

                if current_document.get("filename") == new_filename:
                    logger.warning(
                        "MongoDB references new file. Preserving it: %s",
                        document_id
                    )
                    return True

                new_path.unlink()

        except Exception:
            logger.exception(
                "Could not confirm migration state. "
                "Preserving new encrypted file for recovery: %s",
                document_id
            )

        return metadata_updated
