
import logging
from typing import Any

from vault_crypto.key_management.key_rotation import rotate_master_key

from app.database.connection import get_collection
from app.services.key_manager import (
    get_current_key_version,
    load_master_key,
)
from app.services.key_migration import migrate_document

logger = logging.getLogger(__name__)


def prepare_master_key_rotation() -> dict[str, Any]:
    """
    Generate a new master key without activating it.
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
    old_key: bytes | None,
    new_key: bytes,
    old_key_version: str | None,
    new_key_version: str,
    collection_name: str = "documents",
) -> dict[str, Any]:
    """
    Migrate supplied V1/V2 documents using the specified collection.
    """

    if not isinstance(documents, list):
        raise TypeError("Documents must be provided as a list")

    if not isinstance(new_key, bytes) or len(new_key) != 32:
        raise ValueError("New master key must be exactly 32 bytes")

    if not isinstance(collection_name, str) or not collection_name.strip():
        raise ValueError("Invalid collection name")

    results: dict[str, Any] = {
        "total": len(documents),
        "successful": 0,
        "failed": 0,
        "failed_documents": [],
        "status": "completed",
    }

    for document in documents:
        if not isinstance(document, dict):
            results["failed"] += 1
            results["failed_documents"].append("unknown")
            continue

        document_id = str(document.get("_id", "unknown"))

        try:
            migrated = migrate_document(
                document=document,
                old_key=old_key,
                new_key=new_key,
                old_key_version=old_key_version,
                new_key_version=new_key_version,
                collection_name=collection_name.strip(),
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


def migrate_all_documents(
    new_key: bytes,
    new_key_version: str,
    old_key: bytes | None = None,
    old_key_version: str | None = None,
    collection_name: str = "documents",
) -> dict[str, Any]:
    """
    Discover and migrate eligible V1/V2 documents.

    Includes active, deleted, and legacy records without status.
    Excludes V3 documents.
    Does not activate the new master key.
    """

    if not isinstance(new_key, bytes) or len(new_key) != 32:
        raise ValueError("New master key must be exactly 32 bytes")

    if (
        not isinstance(new_key_version, str)
        or not new_key_version.isdigit()
        or int(new_key_version) < 1
    ):
        raise ValueError("Invalid new key version")

    if not isinstance(collection_name, str) or not collection_name.strip():
        raise ValueError("Invalid collection name")

    collection_name = collection_name.strip()
    collection = get_collection(collection_name)

    eligible_query = {
        "$or": [
            {"encryption_version": 1},
            {"encryption_version": 2},
            {"encryption_version": {"$exists": False}},
        ]
    }

    query = {
        "$and": [
            eligible_query,
            {
                "$or": [
                    {"status": {"$in": ["active", "deleted"]}},
                    {"status": {"$exists": False}},
                ]
            },
        ]
    }

    documents = list(collection.find(query))

    return migrate_documents(
        documents=documents,
        old_key=old_key,
        new_key=new_key,
        old_key_version=old_key_version,
        new_key_version=new_key_version,
        collection_name=collection_name,
    )
