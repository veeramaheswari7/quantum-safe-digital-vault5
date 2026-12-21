
import os
import base64
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr
from pwdlib import PasswordHash

from app.database.connection import database
from app.services.user_key_manager import (
    generate_user_keypair,
    protect_private_key,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

password_hash = PasswordHash.recommended()
users_collection = database["users"]

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from backend/.env")


class UserRegister(BaseModel):
    name: str
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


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

    if len(user.password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 8 characters"
        )

    # 1. Hash the user's login password
    hashed_password = password_hash.hash(user.password)

    # 2. Generate an ML-KEM-768 keypair
    try:
        public_key, private_key = generate_user_keypair()

        # 3. Protect the private key using the user's password
        encrypted_private_key = protect_private_key(
            private_key,
            user.password
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to generate user encryption keys"
        ) from None

    # 4. Prepare the MongoDB user document
    new_user = {
        "name": user.name,
        "email": user.email,
        "password": hashed_password,

        # Post-quantum public key
        "ml_kem_public_key": public_key,

        # Password-protected private key
        "encrypted_private_key": encrypted_private_key,

        "key_algorithm": "ML-KEM-768",
        "key_version": 1,

        "created_at": datetime.now(timezone.utc)
    }

    # 5. Store user and key information
    try:
        result = users_collection.insert_one(new_user)
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to register user"
        ) from None

    return {
        "message": "User registered successfully",
        "user_id": str(result.inserted_id),
        "email": user.email,
        "key_algorithm": "ML-KEM-768",
        "key_generation": "successful"
    }


@router.post("/login")
def login_user(user: UserLogin):

    existing_user = users_collection.find_one({
        "email": user.email
    })

    if not existing_user or not password_hash.verify(
        user.password,
        existing_user["password"]
    ):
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
