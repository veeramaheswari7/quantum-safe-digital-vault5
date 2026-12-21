
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from pwdlib import PasswordHash

from app.database.connection import database
from app.api.security import get_current_user
from app.services.user_key_manager import (
    generate_user_keypair,
    protect_private_key,
)

router = APIRouter(prefix="/api/users", tags=["User Key Management"])

users_collection = database["users"]
password_hash = PasswordHash.recommended()


class KeyMigrationRequest(BaseModel):
    password: str = Field(min_length=8)


@router.post("/migrate-keys")
def migrate_existing_user_keys(
    request: KeyMigrationRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["_id"]

    # Verify the user's current password
    user = users_collection.find_one({"_id": user_id})

    if not user or not password_hash.verify(
        request.password,
        user["password"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid password"
        )

    # Prevent replacing existing keys
    if user.get("ml_kem_public_key") or user.get("encrypted_private_key"):
        raise HTTPException(
            status_code=409,
            detail="User already has ML-KEM keys"
        )

    # Generate and protect the new keypair
    try:
        public_key, private_key = generate_user_keypair()

        encrypted_private_key = protect_private_key(
            private_key,
            request.password
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to generate user encryption keys"
        ) from None

    # Save keys only if they are still missing
    result = users_collection.update_one(
        {
            "_id": user_id,
            "ml_kem_public_key": {"$exists": False},
            "encrypted_private_key": {"$exists": False},
        },
        {
            "$set": {
                "ml_kem_public_key": public_key,
                "encrypted_private_key": encrypted_private_key,
                "key_algorithm": "ML-KEM-768",
                "key_version": 1,
                "keys_created_at": datetime.now(timezone.utc),
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail="User keys already exist or account was modified"
        )

    return {
        "message": "Existing user keys migrated successfully",
        "key_algorithm": "ML-KEM-768",
        "key_generation": "successful"
    }
