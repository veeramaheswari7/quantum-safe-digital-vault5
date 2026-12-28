
import os

import jwt

from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database.connection import database


JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from backend/.env")


security_scheme = HTTPBearer()
users_collection = database["users"]


# --------------------------------------------------
# AUTHENTICATION DEPENDENCY
# --------------------------------------------------

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme)
):
    token = credentials.credentials

    # Validate JWT.
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM]
        )

        user_id = payload.get("sub")

        if not user_id or not ObjectId.is_valid(user_id):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token"
            )

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired"
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )

    # Retrieve the authenticated user.
    try:
        current_user = users_collection.find_one({
            "_id": ObjectId(user_id)
        })

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable"
        ) from None

    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    # Validate JWT token version.
    token_version = payload.get("ver", 0)
    current_token_version = current_user.get("token_version", 0)

    if (
        not isinstance(token_version, int)
        or isinstance(token_version, bool)
        or token_version != current_token_version
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session is no longer valid. Please log in again."
        )

    # Remove sensitive authentication information.
    sensitive_fields = [
        "password",
        "account_recovery_code_hash",
        "account_recovery_failed_attempts",
        "account_recovery_locked_until",
        "recovery_encrypted_private_key",
        "recovery_encrypted_signing_private_key",
        "encrypted_private_key",
        "encrypted_signing_private_key",
    ]

    for field in sensitive_fields:
        current_user.pop(field, None)

    return current_user
