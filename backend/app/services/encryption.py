
import os
import base64
from pathlib import Path

from dotenv import load_dotenv
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import sys

PROJECT_ROOT = Path(__file__).resolve().parents[3]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from vault_crypto.key_management.hkdf import derive_key

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")


# Version 1: Existing static AES key
AES_SECRET_KEY = os.getenv("AES_SECRET_KEY")

if not AES_SECRET_KEY:
    raise RuntimeError("AES_SECRET_KEY is missing from backend/.env")

try:
    KEY = bytes.fromhex(AES_SECRET_KEY)
except ValueError:
    raise RuntimeError("AES_SECRET_KEY must be valid hexadecimal")

if len(KEY) != 32:
    raise RuntimeError("AES_SECRET_KEY must contain exactly 32 bytes")


# Version 2: HKDF master secret
HKDF_MASTER_SECRET = os.getenv("HKDF_MASTER_SECRET")


def get_derived_key(salt: bytes) -> bytes:
    if not HKDF_MASTER_SECRET:
        raise RuntimeError("HKDF_MASTER_SECRET is missing from backend/.env")

    try:
        master_key = bytes.fromhex(HKDF_MASTER_SECRET)
    except ValueError:
        raise RuntimeError("HKDF_MASTER_SECRET must be valid hexadecimal")

    if len(master_key) != 32:
        raise RuntimeError("HKDF_MASTER_SECRET must contain exactly 32 bytes")

    return derive_key(
        input_key=master_key,
        salt=salt,
        info=b"quantum-safe-digital-vault-file-encryption-v2",
        length=32
    )


# Version 1 encryption (existing)
def encrypt_file(file_data: bytes) -> dict:
    nonce = os.urandom(12)

    aesgcm = AESGCM(KEY)

    encrypted_data = aesgcm.encrypt(
        nonce,
        file_data,
        None
    )

    return {
        "nonce": base64.b64encode(nonce).decode("utf-8"),
        "encrypted_data": encrypted_data,
        "encryption_version": 1,
        "encryption_algorithm": "AES-256-GCM"
    }


# Version 2 encryption (HKDF)
def encrypt_file_v2(file_data: bytes) -> dict:
    salt = os.urandom(32)
    nonce = os.urandom(12)

    derived_key = get_derived_key(salt)

    aesgcm = AESGCM(derived_key)

    encrypted_data = aesgcm.encrypt(
        nonce,
        file_data,
        None
    )

    return {
        "nonce": base64.b64encode(nonce).decode("utf-8"),
        "salt": base64.b64encode(salt).decode("utf-8"),
        "encrypted_data": encrypted_data,
        "encryption_version": 2,
        "encryption_algorithm": "AES-256-GCM + HKDF-SHA256"
    }


# Decryption supporting both versions
def decrypt_file(
    nonce: str,
    encrypted_data: bytes,
    encryption_version: int = 1,
    salt: str = None
) -> bytes:

    decoded_nonce = base64.b64decode(nonce)

    if encryption_version == 1:
        decryption_key = KEY

    elif encryption_version == 2:
        if not salt:
            raise ValueError("Salt is required for version 2 decryption")

        decoded_salt = base64.b64decode(salt)
        decryption_key = get_derived_key(decoded_salt)

    else:
        raise ValueError("Unsupported encryption version")

    aesgcm = AESGCM(decryption_key)

    return aesgcm.decrypt(
        decoded_nonce,
        encrypted_data,
        None
    )
