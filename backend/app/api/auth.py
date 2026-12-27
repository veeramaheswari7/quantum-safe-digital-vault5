
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash

from app.database.connection import database
from app.api.security import get_current_user

from app.services.user_key_manager import (
    generate_user_keypair,
    generate_user_signing_keypair,
    protect_private_key,
    unlock_private_key,
    protect_signing_private_key,
    unlock_signing_private_key,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

password_hash = PasswordHash.recommended()
users_collection = database["users"]

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from backend/.env")


# --------------------------------------------------
# REQUEST SCHEMAS
# --------------------------------------------------

class UserRegister(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    login_password: str = Field(min_length=8, max_length=256)
    vault_password: str = Field(min_length=8, max_length=256)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class VaultSetupRequest(BaseModel):
    login_password: str = Field(min_length=1, max_length=256)
    vault_password: str = Field(min_length=8, max_length=256)


class VaultRecoveryRequest(BaseModel):
    recovery_code: str = Field(min_length=1, max_length=256)
    new_vault_password: str = Field(min_length=8, max_length=256)


# --------------------------------------------------
# PASSWORD VALIDATION
# --------------------------------------------------

def validate_different_passwords(login_password, vault_password):
    if login_password == vault_password:
        raise HTTPException(
            status_code=400,
            detail="Login password and vault password must be different"
        )


# --------------------------------------------------
# REGISTER USER
# --------------------------------------------------

@router.post("/register")
def register_user(user: UserRegister):

    existing_user = users_collection.find_one({
        "email": user.email
    })

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered"
        )

    validate_different_passwords(
        user.login_password,
        user.vault_password
    )

    # Hash the login password.
    hashed_password = password_hash.hash(user.login_password)

    # Generate a high-entropy recovery code.
    recovery_code = secrets.token_urlsafe(32)

    try:
        # Generate ML-KEM-768 encryption keys.
        kem_public_key, kem_private_key = generate_user_keypair()

        # Protect the ML-KEM private key using vault password.
        encrypted_kem_private_key = protect_private_key(
            kem_private_key,
            user.vault_password
        )

        # Generate ML-DSA-65 signing keys.
        dsa_public_key, dsa_private_key = (
            generate_user_signing_keypair()
        )

        # Protect the ML-DSA private key using vault password.
        encrypted_dsa_private_key = protect_signing_private_key(
            dsa_private_key,
            user.vault_password
        )

        # Create independent recovery-protected copies.
        recovery_kem_private_key = protect_private_key(
            kem_private_key,
            recovery_code
        )

        recovery_dsa_private_key = protect_signing_private_key(
            dsa_private_key,
            recovery_code
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to generate and protect post-quantum keys"
        ) from None

    new_user = {
        "name": user.name,
        "email": user.email,
        "password": hashed_password,

        # ML-KEM-768
        "ml_kem_public_key": kem_public_key,
        "encrypted_private_key": encrypted_kem_private_key,
        "key_algorithm": "ML-KEM-768",
        "key_version": 1,

        # ML-DSA-65
        "ml_dsa_public_key": dsa_public_key,
        "encrypted_signing_private_key": encrypted_dsa_private_key,
        "signing_algorithm": "ML-DSA-65",
        "signing_key_version": 1,

        # Vault metadata
        "vault_version": 1,

        # Recovery-protected private-key copies
        "recovery_encrypted_private_key": recovery_kem_private_key,
        "recovery_encrypted_signing_private_key": recovery_dsa_private_key,
        "recovery_version": 1,

        "created_at": datetime.now(timezone.utc)
    }

    try:
        result = users_collection.insert_one(new_user)

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to register user"
        ) from None

    # Show the recovery code only in this registration response.
    return {
        "message": "User registered successfully",
        "user_id": str(result.inserted_id),
        "email": user.email,
        "encryption_algorithm": "ML-KEM-768",
        "signing_algorithm": "ML-DSA-65",
        "key_generation": "successful",
        "vault_setup": "successful",
        "recovery_code": recovery_code,
        "recovery_warning": (
            "Save this recovery code securely. "
            "It will not be displayed again."
        )
    }


# --------------------------------------------------
# LOGIN USER
# --------------------------------------------------

@router.post("/login")
def login_user(user: UserLogin):

    existing_user = users_collection.find_one({
        "email": user.email
    })

    if not existing_user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    try:
        password_is_valid = password_hash.verify(
            user.password,
            existing_user.get("password", "")
        )
    except Exception:
        password_is_valid = False

    if not password_is_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    expiration = datetime.now(timezone.utc) + timedelta(minutes=30)

    payload = {
        "sub": str(existing_user["_id"]),
        "email": existing_user["email"],
        "exp": expiration
    }

    access_token = jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM
    )

    return {
        "message": "Login successful",
        "access_token": access_token,
        "token_type": "bearer"
    }


# --------------------------------------------------
# SET UP VAULT FOR EXISTING USERS
# --------------------------------------------------

@router.post("/setup-vault")
def setup_vault(
    request: VaultSetupRequest,
    current_user: dict = Depends(get_current_user)
):
    validate_different_passwords(
        request.login_password,
        request.vault_password
    )

    user_record = users_collection.find_one({
        "_id": current_user["_id"]
    })

    if not user_record:
        raise HTTPException(
            status_code=404,
            detail="User account not found"
        )

    if user_record.get("vault_version") == 1:
        raise HTTPException(
            status_code=409,
            detail="Vault has already been configured"
        )

    # Verify the existing login password.
    try:
        password_is_valid = password_hash.verify(
            request.login_password,
            user_record.get("password", "")
        )
    except Exception:
        password_is_valid = False

    if not password_is_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid login password"
        )

    try:
        # Unlock existing ML-KEM private key.
        kem_private_key = unlock_private_key(
            user_record["encrypted_private_key"],
            request.login_password
        )

        # Unlock existing ML-DSA private key.
        dsa_private_key = unlock_signing_private_key(
            user_record["encrypted_signing_private_key"],
            request.login_password
        )

        # Generate a recovery code for the existing account.
        recovery_code = secrets.token_urlsafe(32)

        # Protect both keys using the new vault password.
        new_kem_package = protect_private_key(
            kem_private_key,
            request.vault_password
        )

        new_dsa_package = protect_signing_private_key(
            dsa_private_key,
            request.vault_password
        )

        # Create independent recovery copies.
        recovery_kem_package = protect_private_key(
            kem_private_key,
            recovery_code
        )

        recovery_dsa_package = protect_signing_private_key(
            dsa_private_key,
            recovery_code
        )

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not migrate existing private keys"
        ) from None

    update_result = users_collection.update_one(
        {
            "_id": current_user["_id"],
            "vault_version": {"$exists": False}
        },
        {
            "$set": {
                "encrypted_private_key": new_kem_package,
                "encrypted_signing_private_key": new_dsa_package,
                "recovery_encrypted_private_key": recovery_kem_package,
                "recovery_encrypted_signing_private_key": recovery_dsa_package,
                "vault_version": 1,
                "recovery_version": 1,
                "vault_updated_at": datetime.now(timezone.utc)
            }
        }
    )

    if update_result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail=(
                "Vault migration could not be completed; "
                "reload the account and check its status"
            )
        )

    return {
        "message": "Vault configured successfully",
        "vault_setup": "successful",
        "recovery_code": recovery_code,
        "recovery_warning": (
            "Save this recovery code securely. "
            "It will not be displayed again."
        )
    }


# --------------------------------------------------
# FORGOT VAULT PASSWORD / RECOVER VAULT
# --------------------------------------------------

@router.post("/recover-vault")
def recover_vault(
    request: VaultRecoveryRequest,
    current_user: dict = Depends(get_current_user)
):
    user_record = users_collection.find_one({
        "_id": current_user["_id"]
    })

    if not user_record:
        raise HTTPException(
            status_code=404,
            detail="User account not found"
        )

    if not user_record.get("recovery_encrypted_private_key") or not user_record.get(
        "recovery_encrypted_signing_private_key"
    ):
        raise HTTPException(
            status_code=400,
            detail="Vault recovery has not been configured"
        )

    try:
        # Unlock both private keys using the current recovery code.
        kem_private_key = unlock_private_key(
            user_record["recovery_encrypted_private_key"],
            request.recovery_code
        )

        dsa_private_key = unlock_signing_private_key(
            user_record["recovery_encrypted_signing_private_key"],
            request.recovery_code
        )

        # Protect both private keys using the new vault password.
        new_kem_package = protect_private_key(
            kem_private_key,
            request.new_vault_password
        )

        new_dsa_package = protect_signing_private_key(
            dsa_private_key,
            request.new_vault_password
        )

        # Generate a fresh recovery code.
        new_recovery_code = secrets.token_urlsafe(32)

        # Create new recovery-protected copies.
        new_recovery_kem_package = protect_private_key(
            kem_private_key,
            new_recovery_code
        )

        new_recovery_dsa_package = protect_signing_private_key(
            dsa_private_key,
            new_recovery_code
        )

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid recovery code or recovery data"
        ) from None

    # Use optimistic concurrency to avoid overwriting a newer
    # recovery code if two recovery requests happen simultaneously.
    current_recovery_version = user_record.get("recovery_version", 1)

    update_result = users_collection.update_one(
        {
            "_id": current_user["_id"],
            "recovery_version": current_recovery_version
        },
        {
            "$set": {
                # Update vault-protected private keys.
                "encrypted_private_key": new_kem_package,
                "encrypted_signing_private_key": new_dsa_package,

                # Replace the old recovery-protected copies.
                "recovery_encrypted_private_key": new_recovery_kem_package,
                "recovery_encrypted_signing_private_key": new_recovery_dsa_package,

                # Increment recovery version.
                "recovery_version": current_recovery_version + 1,

                # Update timestamps.
                "vault_updated_at": datetime.now(timezone.utc),
                "recovery_rotated_at": datetime.now(timezone.utc)
            }
        }
    )

    if update_result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail=(
                "Vault recovery could not be completed. "
                "The recovery credentials may have changed. "
                "Please try again."
            )
        )

    # Return the new recovery code only once.
    return {
        "message": "Vault password recovered successfully",
        "vault_status": "updated",
        "recovery_status": "rotated",
        "recovery_code": new_recovery_code,
        "recovery_warning": (
            "Your previous recovery code is no longer valid. "
            "Save this new recovery code securely. "
            "It will not be displayed again."
        )
    }
