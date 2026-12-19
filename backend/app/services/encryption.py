
import os
import sys
import base64
from pathlib import Path

from dotenv import load_dotenv
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# Add project root to Python path
PROJECT_ROOT = Path(__file__).resolve().parents[3]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from vault_crypto.key_management.hkdf import derive_key

# Load backend environment variables
BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")


# ==========================================
# VERSION 1: Existing static AES-256-GCM key
# ==========================================

AES_SECRET_KEY = os.getenv("AES_SECRET_KEY")

if not AES_SECRET_KEY:
    raise RuntimeError("AES_SECRET_KEY is missing from backend/.env")

try:
    KEY = bytes.fromhex(AES_SECRET_KEY)
except ValueError:
    raise RuntimeError("AES_SECRET_KEY must be valid hexadecimal")

if len(KEY) != 32:
    raise RuntimeError("AES_SECRET_KEY must contain exactly 32 bytes")


# ==========================================
# VERSION 2: HKDF master secret
# ==========================================

HKDF_MASTER_SECRET = os.getenv("HKDF_MASTER_SECRET")


def get_derived_key(
    salt: bytes,
    master_key: bytes = None
) -> bytes:
    """
    Derive an AES-256 key using HKDF-SHA256.

    If master_key is not provided, use the
    HKDF_MASTER_SECRET from backend/.env.
    """

    if master_key is None:

        if not HKDF_MASTER_SECRET:
            raise RuntimeError(
                "HKDF_MASTER_SECRET is missing from backend/.env"
            )

        try:
            master_key = bytes.fromhex(HKDF_MASTER_SECRET)
        except ValueError:
            raise RuntimeError(
                "HKDF_MASTER_SECRET must be valid hexadecimal"
            )

    if not isinstance(master_key, bytes) or len(master_key) != 32:
        raise ValueError(
            "Master key must contain exactly 32 bytes"
        )

    return derive_key(
        input_key=master_key,
        salt=salt,
        info=b"quantum-safe-digital-vault-file-encryption-v2",
        length=32
    )


# ==========================================
# VERSION 1 ENCRYPTION
# ==========================================

def encrypt_file_v1(file_data: bytes) -> dict:
    """Encrypt a file using the existing AES-256-GCM key."""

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


# Backward compatibility with older imports
def encrypt_file(file_data: bytes) -> dict:
    return encrypt_file_v1(file_data)


# ==========================================
# VERSION 2 ENCRYPTION
# ==========================================

def encrypt_file_v2(
    file_data: bytes,
    master_key: bytes = None
) -> dict:
    """
    Encrypt using HKDF-SHA256 + AES-256-GCM.

    An explicit master key can be supplied during
    key rotation. Otherwise, the environment key is used.
    """

    salt = os.urandom(32)
    nonce = os.urandom(12)

    derived_key = get_derived_key(
        salt=salt,
        master_key=master_key
    )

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


# ==========================================
# DECRYPTION: VERSION 1 AND VERSION 2
# ==========================================

def decrypt_file(
    nonce: str,
    encrypted_data: bytes,
    encryption_version: int = 1,
    salt: str = None,
    master_key: bytes = None
) -> bytes:
    """
    Decrypt documents using Version 1 or Version 2.

    Version 1 uses the existing static AES key.
    Version 2 uses HKDF with the supplied master key
    or the default environment master key.
    """

    try:
        decoded_nonce = base64.b64decode(
            nonce,
            validate=True
        )
    except Exception as exc:
        raise ValueError("Invalid nonce encoding") from exc

    if len(decoded_nonce) != 12:
        raise ValueError("AES-GCM nonce must be 12 bytes")

    if encryption_version == 1:

        decryption_key = KEY

    elif encryption_version == 2:

        if not salt:
            raise ValueError(
                "Salt is required for version 2 decryption"
            )

        try:
            decoded_salt = base64.b64decode(
                salt,
                validate=True
            )
        except Exception as exc:
            raise ValueError("Invalid salt encoding") from exc

        if len(decoded_salt) != 32:
            raise ValueError("HKDF salt must be 32 bytes")

        decryption_key = get_derived_key(
            salt=decoded_salt,
            master_key=master_key
        )

    else:
        raise ValueError("Unsupported encryption version")

    aesgcm = AESGCM(decryption_key)

    return aesgcm.decrypt(
        decoded_nonce,
        encrypted_data,
        None
    )
