
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import PyMongoError

from app.api.security import get_current_user
from app.database.connection import database

router = APIRouter(
    prefix="/api/security-center",
    tags=["Security Center"]
)

documents_collection = database["documents"]
users_collection = database["users"]


def field_is_configured(user_id, field_name):
    """
    Check whether a sensitive user field is configured
    without retrieving its value.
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
def get_security_center(
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["_id"]
    owner_id = str(user_id)

    try:
        # Retrieve only non-sensitive account and key metadata.
        user = users_collection.find_one(
            {"_id": user_id},
            {
                "name": 1,
                "email": 1,
                "ml_kem_public_key": 1,
                "ml_dsa_public_key": 1,
                "key_algorithm": 1,
                "key_version": 1,
                "signing_algorithm": 1,
                "signing_key_version": 1,
                "vault_version": 1
            }
        )

        if not user:
            raise HTTPException(
                status_code=404,
                detail="User account not found"
            )

        # DOCUMENT OWNERSHIP FILTERS
        active_filter = {
            "owner_id": owner_id,
            "status": {"$ne": "deleted"}
        }

        deleted_filter = {
            "owner_id": owner_id,
            "status": "deleted"
        }

        # DOCUMENT STATISTICS
        total_documents = documents_collection.count_documents(
            active_filter
        )

        active_documents = total_documents

        deleted_documents = documents_collection.count_documents(
            deleted_filter
        )

        # ENCRYPTION DISTRIBUTION
        encryption_distribution = {
            "v1": documents_collection.count_documents({
                **active_filter,
                "encryption_version": 1
            }),
            "v2": documents_collection.count_documents({
                **active_filter,
                "encryption_version": 2
            }),
            "v3": documents_collection.count_documents({
                **active_filter,
                "encryption_version": 3
            })
        }

        # DOCUMENTS WITH RECORDED SIGNATURE METADATA
        signed_documents = documents_collection.count_documents({
            **active_filter,
            "signature_algorithm": "ML-DSA-65"
        })

        unsigned_documents = max(
            total_documents - signed_documents,
            0
        )

        # POST-QUANTUM KEY CONFIGURATION
        kem_configured = bool(
            user.get("ml_kem_public_key")
        ) and field_is_configured(
            user_id,
            "encrypted_private_key"
        )

        dsa_configured = bool(
            user.get("ml_dsa_public_key")
        ) and field_is_configured(
            user_id,
            "encrypted_signing_private_key"
        )

        # VAULT CONFIGURATION
        vault_configured = (
            user.get("vault_version") == 1
            and field_is_configured(
                user_id,
                "encrypted_private_key"
            )
            and field_is_configured(
                user_id,
                "encrypted_signing_private_key"
            )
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

        # ACCOUNT RECOVERY CONFIGURATION
        account_recovery_configured = field_is_configured(
            user_id,
            "account_recovery_code_hash"
        )

        # SIGNATURE STATUS
        # This checks recorded metadata, not live cryptographic verification.
        if total_documents == 0:
            signature_status = "not_applicable"
        elif unsigned_documents == 0:
            signature_status = "passed"
        else:
            signature_status = "warning"

        # SECURITY CHECKS
        security_checks = [
            {
                "name": "ML-KEM-768 key configuration",
                "status": "passed" if kem_configured else "warning",
                "description": (
                    "Post-quantum key configuration is present."
                    if kem_configured
                    else "ML-KEM key configuration is incomplete."
                )
            },
            {
                "name": "ML-DSA-65 signing configuration",
                "status": "passed" if dsa_configured else "warning",
                "description": (
                    "Post-quantum signing key configuration is present."
                    if dsa_configured
                    else "ML-DSA signing configuration is incomplete."
                )
            },
            {
                "name": "Vault password protection",
                "status": "passed" if vault_configured else "warning",
                "description": (
                    "Encrypted private-key storage is configured."
                    if vault_configured
                    else "Vault setup is incomplete."
                )
            },
            {
                "name": "Vault recovery",
                "status": (
                    "passed" if vault_recovery_configured else "warning"
                ),
                "description": (
                    "Vault recovery configuration is present."
                    if vault_recovery_configured
                    else "Vault recovery is not configured."
                )
            },
            {
                "name": "Account recovery",
                "status": (
                    "passed" if account_recovery_configured else "warning"
                ),
                "description": (
                    "Account recovery is configured."
                    if account_recovery_configured
                    else "Account recovery is not configured."
                )
            },
            {
                "name": "Document signature metadata",
                "status": signature_status,
                "description": (
                    f"{signed_documents} of {total_documents} documents "
                    "have recorded ML-DSA-65 signature metadata. "
                    "This count does not represent live signature verification."
                )
            }
        ]

        warning_count = sum(
            check["status"] == "warning"
            for check in security_checks
        )

        overall_status = (
            "secure"
            if warning_count == 0
            else "attention_required"
        )

        return {
            "overall_status": overall_status,

            "security_checks": security_checks,

            "algorithms": {
                "encryption": "ML-KEM-768",
                "key_derivation": "HKDF-SHA256",
                "data_encryption": "AES-256-GCM",
                "digital_signature": "ML-DSA-65"
            },

            "keys": {
                "ml_kem_configured": kem_configured,
                "ml_kem_version": user.get("key_version"),
                "ml_dsa_configured": dsa_configured,
                "ml_dsa_version": user.get("signing_key_version")
            },

            "recovery": {
                "vault_recovery_configured": (
                    vault_recovery_configured
                ),
                "account_recovery_configured": (
                    account_recovery_configured
                )
            },

            "documents": {
                "total": total_documents,
                "active": active_documents,
                "deleted": deleted_documents,
                "signed": signed_documents,
                "unsigned": unsigned_documents,
                "encryption_distribution": encryption_distribution
            },

            "generated_at": datetime.now(UTC)
        }

    except HTTPException:
        raise

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve security information"
        ) from None
