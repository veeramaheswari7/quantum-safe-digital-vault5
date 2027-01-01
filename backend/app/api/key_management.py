
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import PyMongoError

from app.api.security import get_current_user
from app.database.connection import database

router = APIRouter(
    prefix="/api/key-management",
    tags=["Key Management"]
)

users_collection = database["users"]


def field_is_configured(user_id, field_name):
    """
    Check whether a field contains a configured value
    without retrieving its contents.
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
def get_key_management(
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["_id"]

    try:
        # Retrieve only account and non-sensitive key metadata.
        user = users_collection.find_one(
            {"_id": user_id},
            {
                "name": 1,
                "email": 1,
                "ml_kem_public_key": 1,
                "key_algorithm": 1,
                "key_version": 1,
                "ml_dsa_public_key": 1,
                "signing_algorithm": 1,
                "signing_key_version": 1,
                "vault_version": 1,
                "recovery_version": 1,
                "created_at": 1,
                "vault_updated_at": 1,
                "recovery_rotated_at": 1
            }
        )

        if not user:
            raise HTTPException(
                status_code=404,
                detail="User account not found"
            )

        # KEY CONFIGURATION STATUS
        kem_public_configured = bool(
            user.get("ml_kem_public_key")
        )

        kem_private_protected = field_is_configured(
            user_id,
            "encrypted_private_key"
        )

        dsa_public_configured = bool(
            user.get("ml_dsa_public_key")
        )

        dsa_private_protected = field_is_configured(
            user_id,
            "encrypted_signing_private_key"
        )

        # VAULT RECOVERY CONFIGURATION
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

        # KEY STATUS
        kem_status = (
            "configured"
            if kem_public_configured and kem_private_protected
            else "incomplete"
        )

        dsa_status = (
            "configured"
            if dsa_public_configured and dsa_private_protected
            else "incomplete"
        )

        vault_configured = (
            user.get("vault_version") == 1
            and kem_private_protected
            and dsa_private_protected
        )

        return {
            "account": {
                "name": user.get("name"),
                "email": user.get("email")
            },

            "key_inventory": [
                {
                    "name": "Post-Quantum Encryption Key",
                    "algorithm": user.get(
                        "key_algorithm",
                        "ML-KEM-768"
                    ),
                    "purpose": (
                        "Key encapsulation and shared-secret establishment"
                    ),
                    "version": user.get("key_version"),
                    "status": kem_status,
                    "public_key_configured": kem_public_configured,
                    "private_key_protected": kem_private_protected,
                    "storage_protection": "Scrypt + AES-256-GCM"
                },
                {
                    "name": "Post-Quantum Digital Signing Key",
                    "algorithm": user.get(
                        "signing_algorithm",
                        "ML-DSA-65"
                    ),
                    "purpose": (
                        "Document digital signatures and authenticity verification"
                    ),
                    "version": user.get("signing_key_version"),
                    "status": dsa_status,
                    "public_key_configured": dsa_public_configured,
                    "private_key_protected": dsa_private_protected,
                    "storage_protection": "Scrypt + AES-256-GCM"
                }
            ],

            "vault": {
                "configured": vault_configured,
                "version": user.get("vault_version"),
                "private_keys_password_protected": (
                    kem_private_protected and dsa_private_protected
                ),
                "recovery_configured": vault_recovery_configured,
                "recovery_version": user.get("recovery_version")
            },

            "timestamps": {
                "account_created_at": user.get("created_at"),
                "vault_updated_at": user.get("vault_updated_at"),
                "recovery_rotated_at": user.get("recovery_rotated_at")
            },

            "management_policy": {
                "private_keys_exposed": False,
                "master_key_rotation": "operator_controlled",
                "automatic_key_rotation": False,
                "v3_document_migration": (
                    "Requires a separate authenticated migration workflow"
                )
            },

            "generated_at": datetime.now(UTC)
        }

    except HTTPException:
        raise

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve key management information"
        ) from None
