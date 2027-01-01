
import os
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def derive_key(
    input_key: bytes,
    salt: bytes = None,
    info: bytes = b"quantum-safe-digital-vault",
    length: int = 32
) -> bytes:
    """
    Derive a cryptographic key using HKDF-SHA256.

    Args:
        input_key: Input keying material.
        salt: Optional random salt.
        info: Application-specific context.
        length: Desired output key length in bytes.

    Returns:
        Derived cryptographic key.
    """

    if not input_key:
        raise ValueError("Input key cannot be empty")

    if length <= 0 or length > 8160:
        raise ValueError("Invalid key length for HKDF-SHA256")

    if salt is None:
        salt = os.urandom(32)

    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=length,
        salt=salt,
        info=info
    )

    return hkdf.derive(input_key)
