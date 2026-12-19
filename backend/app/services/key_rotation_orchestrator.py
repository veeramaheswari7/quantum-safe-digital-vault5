
import logging
from typing import Any

from app.services.key_manager import (
    get_current_key_version,
    load_master_key,
)
from app.services.key_migration import migrate_document
from vault_crypto.key_management.key_rotation import rotate_master_key

logger = logging.getLogger(__name__)


def prepare_master_key_rotation() -> dict[str, Any]:
    """
    Prepare a new master key without activating it.

    The existing key remains active until document migration
    has been completed and independently verified.

    The caller is responsible for securely registering the
    returned new key in the configured secret store.
    """

    old_version = get_current_key_version()
    old_key = load_master_key(old_version)

    old_key, new_key = rotate_master_key(old_key)

    new_version = str(int(old_version) + 1)

    return {
        "old_key": old_key,
        "new_key": new_key,
        "old_key_version": old_version,
        "new_key_version": new_version,
        "status": "prepared",
        "activated": False,
    }


def migrate_documents(
    documents: list[dict[str, Any]],
    old_key: bytes,
    new_key: bytes,
    old_key_version: str,
    new_key_version: str,
) -> dict[str, Any]:
    """
    Migrate a supplied list of documents individually.

    This function does not activate the new master key.
    """

    results = {
        "total": len(documents),
        "successful": 0,
        "failed": 0,
        "failed_documents": [],
        "status": "completed",
    }

    for document in documents:
        document_id = str(document.get("_id", "unknown"))

        try:
            migrated = migrate_document(
                document=document,
                old_key=old_key,
                new_key=new_key,
                old_key_version=old_key_version,
                new_key_version=new_key_version,
            )

            if migrated:
                results["successful"] += 1
            else:
                results["failed"] += 1
                results["failed_documents"].append(document_id)

        except Exception:
            logger.exception(
                "Document migration failed: %s",
                document_id,
            )
            results["failed"] += 1
            results["failed_documents"].append(document_id)

    if results["failed"] > 0:
        results["status"] = "incomplete"

    return results
