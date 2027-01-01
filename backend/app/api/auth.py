
import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field

from app.api.security import get_current_user
from app.database.connection import database
from app.services.activity_logger import log_activity
from app.services.user_key_manager import (
    generate_user_keypair,
    generate_user_signing_keypair,
    protect_private_key,
    protect_signing_private_key,
    unlock_private_key,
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


class AccountRecoverySetupRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)


class LoginRecoveryRequest(BaseModel):
    email: EmailStr
    recovery_code: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def validate_different_passwords(login_password, vault_password):
    if login_password == vault_password:
        raise HTTPException(
            status_code=400,
            detail="Login password and vault password must be different"
        )


def hash_recovery_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def verify_password(plain_password: str, stored_hash: str) -> bool:
    try:
        return password_hash.verify(plain_password, stored_hash)
    except Exception:
        return False


def utc_now():
    return datetime.now(UTC)


def recovery_version_filter(version: int):
    return {
        "$or": [
            {"account_recovery_version": version},
            {"account_recovery_version": {"$exists": False}}
        ]
    }


def recovery_lock_filter(now: datetime):
    return {
        "$or": [
            {"account_recovery_locked_until": None},
            {"account_recovery_locked_until": {"$exists": False}},
            {"account_recovery_locked_until": {"$lte": now}}
        ]
    }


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

    hashed_password = password_hash.hash(user.login_password)

    vault_recovery_code = secrets.token_urlsafe(32)

    try:
        kem_public_key, kem_private_key = generate_user_keypair()

        encrypted_kem_private_key = protect_private_key(
            kem_private_key,
            user.vault_password
        )

        dsa_public_key, dsa_private_key = generate_user_signing_keypair()

        encrypted_dsa_private_key = protect_signing_private_key(
            dsa_private_key,
            user.vault_password
        )

        recovery_kem_private_key = protect_private_key(
            kem_private_key,
            vault_recovery_code
        )

        recovery_dsa_private_key = protect_signing_private_key(
            dsa_private_key,
            vault_recovery_code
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

        "ml_kem_public_key": kem_public_key,
        "encrypted_private_key": encrypted_kem_private_key,
        "key_algorithm": "ML-KEM-768",
        "key_version": 1,

        "ml_dsa_public_key": dsa_public_key,
        "encrypted_signing_private_key": encrypted_dsa_private_key,
        "signing_algorithm": "ML-DSA-65",
        "signing_key_version": 1,

        "vault_version": 1,

        "recovery_encrypted_private_key": recovery_kem_private_key,
        "recovery_encrypted_signing_private_key": recovery_dsa_private_key,
        "recovery_version": 1,

        "token_version": 0,

        "account_recovery_code_hash": None,
        "account_recovery_version": 0,
        "account_recovery_failed_attempts": 0,
        "account_recovery_locked_until": None,

        "created_at": utc_now()
    }

    try:
        result = users_collection.insert_one(new_user)

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to register user"
        ) from None

    # ACTIVITY LOG
    log_activity(
        result.inserted_id,
        "user.registered",
        "authentication",
        {
            "result": "success"
        }
    )

    return {
        "message": "User registered successfully",
        "user_id": str(result.inserted_id),
        "email": user.email,
        "encryption_algorithm": "ML-KEM-768",
        "signing_algorithm": "ML-DSA-65",
        "key_generation": "successful",
        "vault_setup": "successful",
        "recovery_code": vault_recovery_code,
        "recovery_warning": (
            "This is your VAULT recovery code. Save it securely. "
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

    password_is_valid = verify_password(
        user.password,
        existing_user.get("password", "")
    )

    if not password_is_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    expiration = utc_now() + timedelta(minutes=30)

    payload = {
        "sub": str(existing_user["_id"]),
        "email": existing_user["email"],
        "ver": existing_user.get("token_version", 0),
        "exp": expiration
    }

    access_token = jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM
    )

    # ACTIVITY LOG
    log_activity(
        existing_user["_id"],
        "user.login",
        "authentication",
        {
            "result": "success"
        }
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

    if not verify_password(
        request.login_password,
        user_record.get("password", "")
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid login password"
        )

    try:
        kem_private_key = unlock_private_key(
            user_record["encrypted_private_key"],
            request.login_password
        )

        dsa_private_key = unlock_signing_private_key(
            user_record["encrypted_signing_private_key"],
            request.login_password
        )

        vault_recovery_code = secrets.token_urlsafe(32)

        new_kem_package = protect_private_key(
            kem_private_key,
            request.vault_password
        )

        new_dsa_package = protect_signing_private_key(
            dsa_private_key,
            request.vault_password
        )

        recovery_kem_package = protect_private_key(
            kem_private_key,
            vault_recovery_code
        )

        recovery_dsa_package = protect_signing_private_key(
            dsa_private_key,
            vault_recovery_code
        )

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not migrate existing private keys"
        ) from None

    result = users_collection.update_one(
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
                "vault_updated_at": utc_now()
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail="Vault migration could not be completed. Reload the account."
        )

    # ACTIVITY LOG
    log_activity(
        current_user["_id"],
        "vault.configured",
        "security",
        {
            "result": "success",
            "recovery_type": "vault"
        }
    )

    return {
        "message": "Vault configured successfully",
        "vault_setup": "successful",
        "recovery_code": vault_recovery_code,
        "recovery_warning": (
            "This is your VAULT recovery code. Save it securely. "
            "It will not be displayed again."
        )
    }


# --------------------------------------------------
# RECOVER VAULT PASSWORD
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

    if (
        not user_record.get("recovery_encrypted_private_key")
        or not user_record.get("recovery_encrypted_signing_private_key")
    ):
        raise HTTPException(
            status_code=400,
            detail="Vault recovery has not been configured"
        )

    try:
        kem_private_key = unlock_private_key(
            user_record["recovery_encrypted_private_key"],
            request.recovery_code
        )

        dsa_private_key = unlock_signing_private_key(
            user_record["recovery_encrypted_signing_private_key"],
            request.recovery_code
        )

        new_kem_package = protect_private_key(
            kem_private_key,
            request.new_vault_password
        )

        new_dsa_package = protect_signing_private_key(
            dsa_private_key,
            request.new_vault_password
        )

        new_recovery_code = secrets.token_urlsafe(32)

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

    current_recovery_version = user_record.get("recovery_version", 1)

    result = users_collection.update_one(
        {
            "_id": current_user["_id"],
            "recovery_version": current_recovery_version
        },
        {
            "$set": {
                "encrypted_private_key": new_kem_package,
                "encrypted_signing_private_key": new_dsa_package,
                "recovery_encrypted_private_key": new_recovery_kem_package,
                "recovery_encrypted_signing_private_key": new_recovery_dsa_package,
                "recovery_version": current_recovery_version + 1,
                "vault_updated_at": utc_now(),
                "recovery_rotated_at": utc_now()
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail="Vault recovery could not be completed. Please try again."
        )

    # ACTIVITY LOG
    log_activity(
        current_user["_id"],
        "vault.recovered",
        "security",
        {
            "result": "success",
            "recovery_type": "vault"
        }
    )

    return {
        "message": "Vault password recovered successfully",
        "vault_status": "updated",
        "recovery_status": "rotated",
        "recovery_code": new_recovery_code,
        "recovery_warning": (
            "Your previous VAULT recovery code is no longer valid. "
            "Save this new code securely."
        )
    }


# --------------------------------------------------
# SET UP ACCOUNT RECOVERY CODE
# --------------------------------------------------

@router.post("/setup-account-recovery")
def setup_account_recovery(
    request: AccountRecoverySetupRequest,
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

    if not verify_password(
        request.current_password,
        user_record.get("password", "")
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid current password"
        )

    account_recovery_code = secrets.token_urlsafe(32)

    account_recovery_hash = hash_recovery_code(
        account_recovery_code
    )

    current_version = user_record.get("account_recovery_version", 0)

    version_filter = recovery_version_filter(current_version)

    query = {
        "_id": current_user["_id"],
        "password": user_record["password"],
        **version_filter
    }

    result = users_collection.update_one(
        query,
        {
            "$set": {
                "account_recovery_code_hash": account_recovery_hash,
                "account_recovery_version": current_version + 1,
                "account_recovery_failed_attempts": 0,
                "account_recovery_locked_until": None,
                "account_recovery_updated_at": utc_now()
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail="Account recovery setup could not be completed. Please try again."
        )

    # ACTIVITY LOG
    log_activity(
        current_user["_id"],
        "account.recovery_configured",
        "security",
        {
            "result": "success",
            "recovery_type": "account"
        }
    )

    return {
        "message": "Account recovery configured successfully",
        "account_recovery_code": account_recovery_code,
        "warning": (
            "This is your ACCOUNT recovery code, not your vault recovery code. "
            "Save it securely. It will not be displayed again."
        )
    }


# --------------------------------------------------
# RECOVER FORGOTTEN LOGIN PASSWORD
# --------------------------------------------------

@router.post("/recover-login")
def recover_login(request: LoginRecoveryRequest):

    user_record = users_collection.find_one({
        "email": request.email
    })

    invalid_recovery = HTTPException(
        status_code=400,
        detail="Invalid recovery details or recovery temporarily unavailable"
    )

    if not user_record:
        raise invalid_recovery

    now = utc_now()

    locked_until = user_record.get("account_recovery_locked_until")

    if locked_until and locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=UTC)

    if locked_until and locked_until > now:
        raise invalid_recovery

    stored_hash = user_record.get("account_recovery_code_hash")

    if not stored_hash:
        raise invalid_recovery

    supplied_hash = hash_recovery_code(request.recovery_code)

    if not hmac.compare_digest(stored_hash, supplied_hash):

        lock_filter = recovery_lock_filter(now)

        failure_query = {
            "_id": user_record["_id"],
            "account_recovery_code_hash": stored_hash,
            **lock_filter
        }

        lock_until = now + timedelta(minutes=15)

        failure_pipeline = [
            {
                "$set": {
                    "account_recovery_failed_attempts": {
                        "$add": [
                            {
                                "$ifNull": [
                                    "$account_recovery_failed_attempts",
                                    0
                                ]
                            },
                            1
                        ]
                    }
                }
            },
            {
                "$set": {
                    "account_recovery_locked_until": {
                        "$cond": [
                            {
                                "$gte": [
                                    "$account_recovery_failed_attempts",
                                    5
                                ]
                            },
                            {"$literal": lock_until},
                            None
                        ]
                    }
                }
            }
        ]

        users_collection.update_one(
            failure_query,
            failure_pipeline
        )

        raise invalid_recovery

    new_recovery_code = secrets.token_urlsafe(32)

    new_recovery_hash = hash_recovery_code(new_recovery_code)

    new_password_hash = password_hash.hash(request.new_password)

    current_version = user_record.get("account_recovery_version", 0)

    version_filter = recovery_version_filter(current_version)
    lock_filter = recovery_lock_filter(now)

    reset_query = {
        "_id": user_record["_id"],
        "account_recovery_code_hash": stored_hash,
        "$and": [
            version_filter,
            lock_filter
        ]
    }

    result = users_collection.update_one(
        reset_query,
        {
            "$set": {
                "password": new_password_hash,
                "account_recovery_code_hash": new_recovery_hash,
                "account_recovery_failed_attempts": 0,
                "account_recovery_locked_until": None,
                "account_recovery_version": current_version + 1,
                "password_updated_at": now
            },
            "$inc": {
                "token_version": 1
            }
        }
    )

    if result.modified_count != 1:
        raise invalid_recovery

    # ACTIVITY LOG
    log_activity(
        user_record["_id"],
        "account.password_reset",
        "security",
        {
            "result": "success",
            "recovery_type": "account"
        }
    )

    return {
        "message": "Login password reset successfully",
        "account_recovery_code": new_recovery_code,
        "warning": (
            "Your previous ACCOUNT recovery code is no longer valid. "
            "Save this new code securely."
        )
    }
