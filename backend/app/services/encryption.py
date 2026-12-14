
import os
import base64
from pathlib import Path

from dotenv import load_dotenv
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

AES_SECRET_KEY = os.getenv("AES_SECRET_KEY")

if not AES_SECRET_KEY:
    raise RuntimeError("AES_SECRET_KEY is missing from backend/.env")

try:
    KEY = bytes.fromhex(AES_SECRET_KEY)
except ValueError:
    raise RuntimeError("AES_SECRET_KEY must be a valid hexadecimal key")

if len(KEY) != 32:
    raise RuntimeError("AES_SECRET_KEY must contain exactly 32 bytes")


def encrypt_file(file_data: bytes) -> dict:
    aesgcm = AESGCM(KEY)

    nonce = os.urandom(12)

    encrypted_data = aesgcm.encrypt(
        nonce,
        file_data,
        None
    )

    return {
        "nonce": base64.b64encode(nonce).decode("utf-8"),
        "encrypted_data": encrypted_data
    }


def decrypt_file(nonce: str, encrypted_data: bytes) -> bytes:
    aesgcm = AESGCM(KEY)

    decoded_nonce = base64.b64decode(nonce)

    return aesgcm.decrypt(
        decoded_nonce,
        encrypted_data,
        None
    )
