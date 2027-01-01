
from vault_crypto.hybrid.hybrid_encryption import (
    decrypt_hybrid,
    encrypt_hybrid,
)
from vault_crypto.post_quantum.ml_kem import (
    CIPHERTEXT_SIZE,
    PRIVATE_KEY_SEED_SIZE,
    PUBLIC_KEY_SIZE,
)


def encrypt_document_v3(
    file_data: bytes,
    recipient_public_key: bytes,
) -> dict:
    """
    Encrypt a document using:
    ML-KEM-768 + HKDF-SHA256 + AES-256-GCM.
    """

    if not isinstance(file_data, bytes):
        raise TypeError("Document data must be bytes")

    if not isinstance(recipient_public_key, bytes):
        raise TypeError("Public key must be bytes")

    if len(recipient_public_key) != PUBLIC_KEY_SIZE:
        raise ValueError("Invalid ML-KEM public key size")

    package = encrypt_hybrid(
        file_data,
        recipient_public_key,
    )

    return {
        "encrypted_data": package["encrypted_data"],
        "kem_ciphertext": package["kem_ciphertext"],
        "salt": package["salt"],
        "nonce": package["nonce"],
        "encryption_version": 3,
        "encryption_algorithm": package["algorithm"],
    }


def decrypt_document_v3(
    encrypted_data: bytes,
    kem_ciphertext: bytes,
    salt: bytes,
    nonce: bytes,
    recipient_private_key: bytes,
) -> bytes:
    """
    Decrypt a V3 document using the user's
    unlocked ML-KEM-768 private key.
    """

    if not isinstance(recipient_private_key, bytes):
        raise TypeError("Private key must be bytes")

    if len(recipient_private_key) != PRIVATE_KEY_SEED_SIZE:
        raise ValueError("Invalid ML-KEM private key size")

    if not isinstance(kem_ciphertext, bytes):
        raise TypeError("Invalid KEM ciphertext")

    if len(kem_ciphertext) != CIPHERTEXT_SIZE:
        raise ValueError("Invalid KEM ciphertext size")

    if not isinstance(salt, bytes):
        raise TypeError("HKDF salt must be bytes")

    if len(salt) != 32:
        raise ValueError("Invalid HKDF salt")

    if not isinstance(nonce, bytes):
        raise TypeError("AES-GCM nonce must be bytes")

    if len(nonce) != 12:
        raise ValueError("Invalid AES-GCM nonce")

    if not isinstance(encrypted_data, bytes):
        raise TypeError("Encrypted data must be bytes")

    package = {
        "algorithm": "ML-KEM-768+HKDF-SHA256+AES-256-GCM",
        "encryption_version": 1,
        "kem_ciphertext": kem_ciphertext,
        "salt": salt,
        "nonce": nonce,
        "encrypted_data": encrypted_data,
    }

    return decrypt_hybrid(
        package,
        recipient_private_key,
    )
