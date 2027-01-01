
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import PyMongoError

from app.api.security import get_current_user
from app.database.connection import database

router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"]
)

documents_collection = database["documents"]
users_collection = database["users"]


def serialize_date(value):
    """Convert datetime values into JSON-compatible strings."""
    if isinstance(value, datetime):
        return value.isoformat()
    return None


def field_is_configured(user_id, field_name):
    """
    Check whether a user field contains a configured value
    without retrieving the sensitive value itself.
    """
    return users_collection.count_documents(
        {
            "_id": user_id,
            field_name: {
                "$exists": True,
                "$nin": [None, ""]
            }
        },
        limit=1
    ) > 0


@router.get("/")
def get_dashboard(
    current_user: dict = Depends(get_current_user)
):
    owner_id = str(current_user["_id"])
    user_id = current_user["_id"]

    active_query = {
        "owner_id": owner_id,
        "status": {"$ne": "deleted"}
    }

    trash_query = {
        "owner_id": owner_id,
        "status": "deleted"
    }

    try:
        # DOCUMENT STATISTICS
        total_documents = documents_collection.count_documents(
            active_query
        )

        deleted_documents = documents_collection.count_documents(
            trash_query
        )

        # STORAGE USAGE
        storage_result = list(
            documents_collection.aggregate([
                {"$match": active_query},
                {
                    "$group": {
                        "_id": None,
                        "total_size": {
                            "$sum": {
                                "$ifNull": ["$file_size", 0]
                            }
                        }
                    }
                }
            ])
        )

        storage_used = (
            storage_result[0]["total_size"]
            if storage_result else 0
        )

        # ENCRYPTION VERSION STATISTICS
        encryption_versions = {
            "v1": documents_collection.count_documents({
                **active_query,
                "encryption_version": 1
            }),
            "v2": documents_collection.count_documents({
                **active_query,
                "encryption_version": 2
            }),
            "v3": documents_collection.count_documents({
                **active_query,
                "encryption_version": 3
            }),
            "unknown": documents_collection.count_documents({
                **active_query,
                "encryption_version": {
                    "$nin": [1, 2, 3]
                }
            })
        }

        # DOCUMENTS WITH RECORDED SIGNATURE METADATA
        signed_documents = documents_collection.count_documents({
            **active_query,
            "signature_algorithm": "ML-DSA-65"
        })

        # RECENT DOCUMENTS
        recent_documents = list(
            documents_collection.find(
                active_query,
                {
                    "title": 1,
                    "original_filename": 1,
                    "file_type": 1,
                    "file_size": 1,
                    "encryption_version": 1,
                    "encryption_algorithm": 1,
                    "signature_algorithm": 1,
                    "created_at": 1,
                    "signed_at": 1
                }
            )
            .sort("created_at", -1)
            .limit(5)
        )

        for document in recent_documents:
            document["_id"] = str(document["_id"])

            document["created_at"] = serialize_date(
                document.get("created_at")
            )

            document["signed_at"] = serialize_date(
                document.get("signed_at")
            )

        # ACCOUNT INFORMATION
        # Retrieve only non-sensitive account and public-key metadata.
        user_record = users_collection.find_one(
            {"_id": user_id},
            {
                "name": 1,
                "email": 1,
                "created_at": 1,
                "ml_kem_public_key": 1,
                "ml_dsa_public_key": 1,
                "key_algorithm": 1,
                "key_version": 1,
                "signing_algorithm": 1,
                "signing_key_version": 1,
                "vault_version": 1
            }
        )

        if not user_record:
            raise HTTPException(
                status_code=404,
                detail="User account not found"
            )

        # POST-QUANTUM KEY STATUS
        kem_ready = bool(
            user_record.get("ml_kem_public_key")
        )

        dsa_ready = bool(
            user_record.get("ml_dsa_public_key")
        )

        # CHECK RECOVERY CONFIGURATION WITHOUT FETCHING SECRETS
        vault_recovery_configured = (
            field_is_configured(
                user_id,
                "recovery_encrypted_private_key"
            )
            and field_is_configured(
                user_id,
                "recovery_encrypted_signing_private_key"
            )
        )

        account_recovery_configured = field_is_configured(
            user_id,
            "account_recovery_code_hash"
        )

        return {
            "account": {
                "name": user_record.get("name", ""),
                "email": user_record.get("email", ""),
                "created_at": serialize_date(
                    user_record.get("created_at")
                )
            },

            "documents": {
                "total": total_documents,
                "deleted": deleted_documents,
                "storage_used_bytes": storage_used,
                "storage_used_mb": round(
                    storage_used / (1024 * 1024), 2
                ),
                "signed": signed_documents,
                "encryption_versions": encryption_versions
            },

            "post_quantum_security": {
                "ml_kem": {
                    "configured": kem_ready,
                    "algorithm": (
                        user_record.get("key_algorithm")
                        if kem_ready else None
                    ),
                    "key_version": user_record.get("key_version")
                },

                "ml_dsa": {
                    "configured": dsa_ready,
                    "algorithm": (
                        user_record.get("signing_algorithm")
                        if dsa_ready else None
                    ),
                    "key_version": user_record.get(
                        "signing_key_version"
                    )
                }
            },

            "vault": {
                "configured": (
                    user_record.get("vault_version") == 1
                ),
                "recovery_configured": vault_recovery_configured,
                "account_recovery_configured": (
                    account_recovery_configured
                )
            },

            "recent_documents": recent_documents,

            "generated_at": datetime.now(
                UTC
            ).isoformat()
        }

    except HTTPException:
        raise

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Dashboard data is temporarily unavailable"
        ) from None
