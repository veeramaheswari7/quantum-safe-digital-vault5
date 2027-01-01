
import logging
import os
import uuid
from pathlib import Path
from typing import Any

from app.database.connection import get_collection
from app.services.encryption import decrypt_file, encrypt_file_v2
from app.services.key_manager import load_master_key

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]

UPLOAD_DIR = BASE_DIR / "uploads"
TRASH_DIR = BASE_DIR / "trash"


def migrate_document(
    document: dict[str, Any],
    old_key: bytes | None = None,
    new_key: bytes | None = None,
    old_key_version: str | None = None,
    new_key_version: str | None = None,
    collection_name: str = "documents",
) -> bool:
    """
    Safely migrate a V1 or V2 encrypted document to V2.

    Supports:
    - V1 to V2 migration.
    - V2 to V2 key rotation.
    - Multiple source key versions.
    - Active and deleted documents.
    - Isolated test collections.

    Preserves encrypted files when MongoDB update status
    cannot be confirmed.
    """

    # Validate the new master key.
    if not isinstance(new_key, bytes) or len(new_key) != 32:
        raise ValueError("New master key must be exactly 32 bytes")

    if (
        not isinstance(new_key_version, str)
        or not new_key_version.isdigit()
    ):
        raise ValueError("New key version must be numeric")

    if (
        old_key_version is not None
        and (
            not isinstance(old_key_version, str)
            or not old_key_version.isdigit()
        )
    ):
        raise ValueError("Old key version must be numeric")

    if (
        old_key_version is not None
        and old_key_version == new_key_version
    ):
        raise ValueError("Old and new key versions must differ")

    # Validate collection name.
    if (
        not isinstance(collection_name, str)
        or not collection_name.strip()
    ):
        raise ValueError("Invalid collection name")

    # Validate document.
    if not isinstance(document, dict):
        raise TypeError("Document must be a dictionary")

    document_id = document.get("_id")
    old_filename = document.get("filename")

    if document_id is None:
        logger.error("Document ID missing")
        return False

    if (
        not isinstance(old_filename, str)
        or not old_filename
        or Path(old_filename).name != old_filename
        or "/" in old_filename
        or "\\" in old_filename
        or ":" in old_filename
        or any(ord(char) < 32 for char in old_filename)
    ):
        logger.error("Invalid filename: %s", document_id)
        return False

    encryption_version = document.get("encryption_version", 1)

    if (
        not isinstance(encryption_version, int)
        or isinstance(encryption_version, bool)
        or encryption_version not in (1, 2)
    ):
        logger.warning(
            "Unsupported encryption version: %s",
            document_id,
        )
        return False

    status = document.get("status", "active")

    if status not in ("active", "deleted"):
        logger.warning("Invalid document status: %s", document_id)
        return False

    # Select correct storage directory.
    storage_dir = TRASH_DIR if status == "deleted" else UPLOAD_DIR
    old_path = storage_dir / old_filename

    if not old_path.is_file():
        logger.error("Encrypted file missing: %s", document_id)
        return False

    nonce = document.get("nonce")

    if not nonce:
        logger.error("Nonce missing: %s", document_id)
        return False

    source_key = None
    salt = None

    # Resolve source key for V2 documents.
    if encryption_version == 2:
        raw_key_version = document.get("key_version")

        if raw_key_version is None:
            raw_key_version = old_key_version

        document_key_version = str(raw_key_version or "")

        if not document_key_version.isdigit():
            logger.error(
                "Invalid or missing key version: %s",
                document_id,
            )
            return False

        if document_key_version == new_key_version:
            raise ValueError(
                "Document's current key version and new key version "
                "must differ"
            )

        # Use explicitly supplied key only when its version matches.
        if (
            old_key is not None
            and old_key_version == document_key_version
        ):
            source_key = old_key
        else:
            # Load the key belonging to this particular document.
            source_key = load_master_key(document_key_version)

        if not isinstance(source_key, bytes) or len(source_key) != 32:
            raise ValueError("Old master key must be exactly 32 bytes")

        if source_key == new_key:
            raise ValueError("Old and new master keys must differ")

        salt = document.get("salt")

        if not salt:
            logger.error("Salt missing: %s", document_id)
            return False

    # Generate unique destination paths.
    new_filename = f"{uuid.uuid4().hex}.enc"
    new_path = storage_dir / new_filename
    temp_path = storage_dir / f".{new_filename}.tmp"

    metadata_updated = False

    try:
        # Read original encrypted data.
        encrypted_data = old_path.read_bytes()

        # Decrypt using original encryption version.
        if encryption_version == 1:
            plaintext = decrypt_file(
                nonce=nonce,
                encrypted_data=encrypted_data,
                encryption_version=1,
            )
        else:
            plaintext = decrypt_file(
                nonce=nonce,
                encrypted_data=encrypted_data,
                encryption_version=2,
                salt=salt,
                master_key=source_key,
            )

        # Encrypt using the new master key.
        encrypted_result = encrypt_file_v2(
            plaintext,
            master_key=new_key,
        )

        # Verify the newly encrypted ciphertext.
        verified_plaintext = decrypt_file(
            nonce=encrypted_result["nonce"],
            encrypted_data=encrypted_result["encrypted_data"],
            encryption_version=2,
            salt=encrypted_result["salt"],
            master_key=new_key,
        )

        if verified_plaintext != plaintext:
            raise ValueError("Migration verification failed")

        # Write new ciphertext to a temporary file.
        with open(temp_path, "xb") as temp_file:
            temp_file.write(encrypted_result["encrypted_data"])
            temp_file.flush()
            os.fsync(temp_file.fileno())

        # Publish new ciphertext.
        os.replace(temp_path, new_path)

        # Build optimistic MongoDB update filter.
        query = {
            "_id": document_id,
            "filename": old_filename,
            "nonce": nonce,
        }

        # Isolate test documents when a test run ID exists.
        if "test_run_id" in document:
            query["test_run_id"] = document["test_run_id"]

        # Match original status.
        if "status" in document:
            query["status"] = status
        else:
            query["status"] = {"$exists": False}

        # Match original encryption version.
        if "encryption_version" in document:
            query["encryption_version"] = encryption_version
        else:
            query["encryption_version"] = {"$exists": False}

        # Match original V2 key metadata.
        if encryption_version == 2:
            query["salt"] = salt
            query["key_version"] = document.get(
                "key_version",
                {"$exists": False},
            )

        # Obtain database and selected collection.
        collection = get_collection(collection_name)

        # Update metadata only if original metadata is unchanged.
        result = collection.update_one(
            query,
            {
                "$set": {
                    "filename": new_filename,
                    "nonce": encrypted_result["nonce"],
                    "salt": encrypted_result["salt"],
                    "encryption_version": 2,
                    "encryption_algorithm": encrypted_result[
                        "encryption_algorithm"
                    ],
                    "key_version": new_key_version,
                }
            },
        )

        if result.matched_count != 1:
            raise RuntimeError("Document metadata update failed")

        metadata_updated = True

        # Remove old ciphertext after confirmed metadata update.
        try:
            old_path.unlink()
        except OSError:
            logger.exception(
                "Old encrypted file cleanup failed: %s",
                document_id,
            )

        logger.info(
            "Migrated document %s from encryption V%s to key V%s",
            document_id,
            encryption_version,
            new_key_version,
        )

        return True

    except Exception:
        # Broad catch is intentional: migration must reconcile
        # uncertain database outcomes and preserve recoverable files.
        logger.exception(
            "Migration failed for document %s",
            document_id,
        )

        # Remove unpublished temporary file.
        try:
            if temp_path.exists():
                temp_path.unlink()
        except OSError:
            logger.exception("Temporary file cleanup failed")

        # Resolve uncertain MongoDB update state.
        if new_path.exists() and not metadata_updated:
            try:
                collection = get_collection(collection_name)

                reconciliation_query = {"_id": document_id}

                if "test_run_id" in document:
                    reconciliation_query["test_run_id"] = (
                        document["test_run_id"]
                    )

                current_document = collection.find_one(
                    reconciliation_query
                )

                if current_document is None:
                    logger.warning(
                        "Document state unknown. Preserving new file: %s",
                        new_path,
                    )
                    return False

                # Check whether all new metadata was published.
                migration_confirmed = (
                    current_document.get("filename") == new_filename
                    and current_document.get("nonce")
                    == encrypted_result["nonce"]
                    and current_document.get("salt")
                    == encrypted_result["salt"]
                    and current_document.get("encryption_version") == 2
                    and current_document.get("key_version")
                    == new_key_version
                )

                if migration_confirmed:
                    logger.warning(
                        "MongoDB references new ciphertext: %s",
                        document_id,
                    )
                    return True

                # Check whether the original metadata is unchanged.
                original_metadata_unchanged = (
                    current_document.get("filename") == old_filename
                    and current_document.get("nonce") == nonce
                    and current_document.get("status", "active") == status
                    and current_document.get(
                        "encryption_version",
                        1,
                    ) == encryption_version
                )

                if encryption_version == 2:
                    original_metadata_unchanged = (
                        original_metadata_unchanged
                        and current_document.get("salt") == salt
                        and current_document.get("key_version")
                        == document.get("key_version")
                    )

                if original_metadata_unchanged:
                    new_path.unlink()

                    logger.info(
                        "Original document remains unchanged: %s",
                        document_id,
                    )
                    return False

                # Do not delete new ciphertext if state is uncertain.
                logger.warning(
                    "Migration state uncertain. "
                    "Preserving new ciphertext: %s",
                    new_path,
                )

            except Exception:
                # Preserve ciphertext if reconciliation itself fails.
                logger.exception(
                    "Could not confirm migration state. "
                    "Preserving new ciphertext: %s",
                    new_path,
                )

        return metadata_updated
