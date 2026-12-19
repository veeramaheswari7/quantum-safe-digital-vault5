
"""
ML-KEM-768 implementation for Quantum-Safe Digital Vault.

Standard: NIST FIPS 203
Library: cryptography
"""

from cryptography.hazmat.primitives.asymmetric.mlkem import (
    MLKEM768PrivateKey,
    MLKEM768PublicKey,
)

# Standard ML-KEM-768 sizes (bytes)
PUBLIC_KEY_SIZE = 1184
PRIVATE_KEY_SEED_SIZE = 64
CIPHERTEXT_SIZE = 1088
SHARED_SECRET_SIZE = 32


def generate_ml_kem_keypair() -> tuple[bytes, bytes]:
    """
    Generate an ML-KEM-768 key pair.

    Returns:
        (public_key_bytes, private_key_seed)

    The private key seed must be protected.
    """
    private_key = MLKEM768PrivateKey.generate()
    public_key = private_key.public_key()

    public_key_bytes = public_key.public_bytes_raw()
    private_key_seed = private_key.private_bytes_raw()

    return public_key_bytes, private_key_seed


def encapsulate_shared_secret(
    public_key_bytes: bytes,
) -> tuple[bytes, bytes]:
    """
    Encapsulate a shared secret using the recipient's public key.

    Returns:
        (shared_secret, ciphertext)
    """
    if not isinstance(public_key_bytes, (bytes, bytearray, memoryview)):
        raise TypeError("Public key must be bytes-like")

    if len(public_key_bytes) != PUBLIC_KEY_SIZE:
        raise ValueError("Invalid ML-KEM-768 public key length")

    public_key = MLKEM768PublicKey.from_public_bytes(
        bytes(public_key_bytes)
    )

    shared_secret, ciphertext = public_key.encapsulate()

    return shared_secret, ciphertext


def decapsulate_shared_secret(
    private_key_seed: bytes,
    ciphertext: bytes,
) -> bytes:
    """
    Recover the shared secret using the recipient's private key seed.
    """
    if not isinstance(private_key_seed, (bytes, bytearray, memoryview)):
        raise TypeError("Private key seed must be bytes-like")

    if not isinstance(ciphertext, (bytes, bytearray, memoryview)):
        raise TypeError("Ciphertext must be bytes-like")

    if len(private_key_seed) != PRIVATE_KEY_SEED_SIZE:
        raise ValueError("Invalid ML-KEM-768 private key seed length")

    if len(ciphertext) != CIPHERTEXT_SIZE:
        raise ValueError("Invalid ML-KEM-768 ciphertext length")

    private_key = MLKEM768PrivateKey.from_seed_bytes(
        bytes(private_key_seed)
    )

    shared_secret = private_key.decapsulate(bytes(ciphertext))

    return shared_secret
