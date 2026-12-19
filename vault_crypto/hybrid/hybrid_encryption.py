
"""
Hybrid encryption using:
- ML-KEM-768 (NIST FIPS 203)
- HKDF-SHA256
- AES-256-GCM

The ML-KEM shared secret is used to derive an AES key.
"""

import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes

from vault_crypto.post_quantum.ml_kem import (
    encapsulate_shared_secret,
    decapsulate_shared_secret,
    CIPHERTEXT_SIZE,
    PUBLIC_KEY_SIZE,
    PRIVATE_KEY_SEED_SIZE,
)


HKDF_SALT_SIZE = 32
NONCE_SIZE = 12
AES_KEY_SIZE = 32

HKDF_INFO = b"quantum-safe-digital-vault-hybrid-v1"
AAD_PREFIX = b"QSDV-HYBRID-V1"


def derive_hybrid_key(shared_secret: bytes, salt: bytes) -> bytes:
    """Derive a 256-bit AES key from an ML-KEM shared secret."""

    if not isinstance(shared_secret, bytes) or len(shared_secret) != 32:
        raise ValueError("Invalid ML-KEM shared secret")

    if not isinstance(salt, bytes) or len(salt) != HKDF_SALT_SIZE:
        raise ValueError("Invalid HKDF salt")

    return HKDF(
        algorithm=hashes.SHA256(),
        length=AES_KEY_SIZE,
        salt=salt,
        info=HKDF_INFO,
    ).derive(shared_secret)


def encrypt_hybrid(
    plaintext: bytes,
    recipient_public_key: bytes,
) -> dict:
    """
    Encrypt document data using ML-KEM-768 and AES-256-GCM.

    Returns a dictionary containing the KEM ciphertext,
    HKDF salt, AES nonce and encrypted document.
    """

    if not isinstance(plaintext, bytes):
        raise TypeError("Plaintext must be bytes")

    if not isinstance(recipient_public_key, bytes):
        raise TypeError("Recipient public key must be bytes")

    if len(recipient_public_key) != PUBLIC_KEY_SIZE:
        raise ValueError("Invalid ML-KEM-768 public key length")

    # Establish a shared secret with the recipient.
    shared_secret, kem_ciphertext = encapsulate_shared_secret(
        recipient_public_key
    )

    # Generate independent random salt and nonce.
    salt = os.urandom(HKDF_SALT_SIZE)
    nonce = os.urandom(NONCE_SIZE)

    # Derive AES-256 key.
    aes_key = derive_hybrid_key(shared_secret, salt)

    # Authenticate encryption metadata.
    aad = AAD_PREFIX + kem_ciphertext + salt

    # Encrypt document.
    aesgcm = AESGCM(aes_key)
    encrypted_data = aesgcm.encrypt(
        nonce,
        plaintext,
        aad,
    )

    return {
        "algorithm": "ML-KEM-768+HKDF-SHA256+AES-256-GCM",
        "encryption_version": 1,
        "kem_ciphertext": kem_ciphertext,
        "salt": salt,
        "nonce": nonce,
        "encrypted_data": encrypted_data,
    }


def decrypt_hybrid(
    encrypted_package: dict,
    recipient_private_key: bytes,
) -> bytes:
    """
    Decrypt a hybrid-encrypted document using the recipient's
    ML-KEM-768 private key seed.
    """

    if not isinstance(encrypted_package, dict):
        raise TypeError("Encrypted package must be a dictionary")

    if not isinstance(recipient_private_key, bytes):
        raise TypeError("Private key must be bytes")

    if len(recipient_private_key) != PRIVATE_KEY_SEED_SIZE:
        raise ValueError("Invalid ML-KEM-768 private key seed length")

    if encrypted_package.get("algorithm") != (
        "ML-KEM-768+HKDF-SHA256+AES-256-GCM"
    ):
        raise ValueError("Unsupported encryption algorithm")

    if encrypted_package.get("encryption_version") != 1:
        raise ValueError("Unsupported encryption version")

    kem_ciphertext = encrypted_package.get("kem_ciphertext")
    salt = encrypted_package.get("salt")
    nonce = encrypted_package.get("nonce")
    encrypted_data = encrypted_package.get("encrypted_data")

    if not isinstance(kem_ciphertext, bytes):
        raise ValueError("Invalid KEM ciphertext")

    if len(kem_ciphertext) != CIPHERTEXT_SIZE:
        raise ValueError("Invalid KEM ciphertext length")

    if not isinstance(salt, bytes) or len(salt) != HKDF_SALT_SIZE:
        raise ValueError("Invalid HKDF salt")

    if not isinstance(nonce, bytes) or len(nonce) != NONCE_SIZE:
        raise ValueError("Invalid AES-GCM nonce")

    if not isinstance(encrypted_data, bytes) or len(encrypted_data) < 16:
        raise ValueError("Invalid encrypted document data")

    # Recover the shared secret.
    shared_secret = decapsulate_shared_secret(
        recipient_private_key,
        kem_ciphertext,
    )

    # Derive the same AES key.
    aes_key = derive_hybrid_key(shared_secret, salt)

    # Reconstruct authenticated metadata.
    aad = AAD_PREFIX + kem_ciphertext + salt

    # Authenticate and decrypt document.
    aesgcm = AESGCM(aes_key)

    return aesgcm.decrypt(
        nonce,
        encrypted_data,
        aad,
    )
