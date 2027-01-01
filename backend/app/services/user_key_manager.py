
import secrets
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from vault_crypto.post_quantum.ml_dsa import (
    generate_ml_dsa_keypair,
)
from vault_crypto.post_quantum.ml_kem import (
    generate_ml_kem_keypair,
)

# ML-KEM-768 key sizes
KEM_PUBLIC_KEY_SIZE = 1184
KEM_PRIVATE_KEY_SEED_SIZE = 64

# ML-DSA-65 key sizes
DSA_PUBLIC_KEY_SIZE = 1952
DSA_PRIVATE_KEY_SEED_SIZE = 32

# Private-key protection settings
SALT_SIZE = 16
NONCE_SIZE = 12
WRAPPING_KEY_SIZE = 32

SCRYPT_LENGTH = 32
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1

KEM_PRIVATE_KEY_AAD = b"QSDV-ML-KEM-768-PRIVATE-KEY-V1"
DSA_PRIVATE_KEY_AAD = b"QSDV-ML-DSA-65-PRIVATE-KEY-V1"


def generate_user_keypair() -> tuple[bytes, bytes]:
    """Generate an ML-KEM-768 public/private keypair."""

    public_key, private_key = generate_ml_kem_keypair()

    if len(public_key) != KEM_PUBLIC_KEY_SIZE:
        raise ValueError("Invalid ML-KEM public key size")

    if len(private_key) != KEM_PRIVATE_KEY_SEED_SIZE:
        raise ValueError("Invalid ML-KEM private key size")

    return public_key, private_key


def generate_user_signing_keypair() -> tuple[bytes, bytes]:
    """Generate an ML-DSA-65 public/private signing keypair."""

    public_key, private_key = generate_ml_dsa_keypair()

    if len(public_key) != DSA_PUBLIC_KEY_SIZE:
        raise ValueError("Invalid ML-DSA public key size")

    if len(private_key) != DSA_PRIVATE_KEY_SEED_SIZE:
        raise ValueError("Invalid ML-DSA private key seed size")

    return public_key, private_key


def derive_wrapping_key(password: str, salt: bytes) -> bytes:
    """Derive a private-key wrapping key from the user's password."""

    if not isinstance(password, str) or not password:
        raise ValueError("Password must not be empty")

    if not isinstance(salt, bytes) or len(salt) != SALT_SIZE:
        raise ValueError("Invalid Scrypt salt")

    kdf = Scrypt(
        salt=salt,
        length=SCRYPT_LENGTH,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
    )

    return kdf.derive(password.encode("utf-8"))


def _protect_private_key(
    private_key: bytes,
    password: str,
    expected_size: int,
    aad: bytes,
) -> dict[str, Any]:
    """Protect a private-key seed using password-derived AES-256-GCM."""

    if not isinstance(private_key, bytes):
        raise TypeError("Private key must be bytes")

    if len(private_key) != expected_size:
        raise ValueError("Invalid private key size")

    salt = secrets.token_bytes(SALT_SIZE)
    nonce = secrets.token_bytes(NONCE_SIZE)

    wrapping_key = derive_wrapping_key(password, salt)

    encrypted_private_key = AESGCM(wrapping_key).encrypt(
        nonce,
        private_key,
        aad,
    )

    return {
        "algorithm": "AES-256-GCM",
        "kdf": "Scrypt",
        "kdf_parameters": {
            "n": SCRYPT_N,
            "r": SCRYPT_R,
            "p": SCRYPT_P,
            "length": SCRYPT_LENGTH,
        },
        "salt": salt,
        "nonce": nonce,
        "encrypted_private_key": encrypted_private_key,
        "version": 1,
    }


def _unlock_private_key(
    encrypted_package: dict[str, Any],
    password: str,
    expected_size: int,
    aad: bytes,
) -> bytes:
    """Unlock and validate a protected private-key seed."""

    if not isinstance(encrypted_package, dict):
        raise TypeError("Invalid encrypted private-key package")

    if type(encrypted_package.get("version")) is not int:
        raise ValueError("Invalid private-key package version")

    if encrypted_package.get("version") != 1:
        raise ValueError("Unsupported private-key package version")

    if encrypted_package.get("algorithm") != "AES-256-GCM":
        raise ValueError("Unsupported encryption algorithm")

    if encrypted_package.get("kdf") != "Scrypt":
        raise ValueError("Unsupported key derivation function")

    salt = encrypted_package.get("salt")
    nonce = encrypted_package.get("nonce")
    ciphertext = encrypted_package.get("encrypted_private_key")

    if not isinstance(salt, bytes) or len(salt) != SALT_SIZE:
        raise ValueError("Invalid salt")

    if not isinstance(nonce, bytes) or len(nonce) != NONCE_SIZE:
        raise ValueError("Invalid nonce")

    if (
        not isinstance(ciphertext, bytes)
        or len(ciphertext) < 16
    ):
        raise ValueError("Invalid encrypted private key")

    expected_parameters = {
        "n": SCRYPT_N,
        "r": SCRYPT_R,
        "p": SCRYPT_P,
        "length": SCRYPT_LENGTH,
    }

    if encrypted_package.get("kdf_parameters") != expected_parameters:
        raise ValueError("Unsupported Scrypt parameters")

    wrapping_key = derive_wrapping_key(password, salt)

    try:
        private_key = AESGCM(wrapping_key).decrypt(
            nonce,
            ciphertext,
            aad,
        )
    except InvalidTag:
        raise ValueError("Unable to unlock private key") from None

    if len(private_key) != expected_size:
        raise ValueError("Invalid decrypted private key size")

    return private_key


def protect_private_key(
    private_key: bytes,
    password: str,
) -> dict[str, Any]:
    """Protect an ML-KEM-768 private key."""

    return _protect_private_key(
        private_key,
        password,
        KEM_PRIVATE_KEY_SEED_SIZE,
        KEM_PRIVATE_KEY_AAD,
    )


def unlock_private_key(
    encrypted_package: dict[str, Any],
    password: str,
) -> bytes:
    """Unlock an ML-KEM-768 private key."""

    return _unlock_private_key(
        encrypted_package,
        password,
        KEM_PRIVATE_KEY_SEED_SIZE,
        KEM_PRIVATE_KEY_AAD,
    )


def protect_signing_private_key(
    private_key: bytes,
    password: str,
) -> dict[str, Any]:
    """Protect an ML-DSA-65 signing private-key seed."""

    return _protect_private_key(
        private_key,
        password,
        DSA_PRIVATE_KEY_SEED_SIZE,
        DSA_PRIVATE_KEY_AAD,
    )


def unlock_signing_private_key(
    encrypted_package: dict[str, Any],
    password: str,
) -> bytes:
    """Unlock an ML-DSA-65 signing private-key seed."""

    return _unlock_private_key(
        encrypted_package,
        password,
        DSA_PRIVATE_KEY_SEED_SIZE,
        DSA_PRIVATE_KEY_AAD,
    )
