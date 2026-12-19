
import secrets


def generate_master_key(length: int = 32) -> bytes:
    """
    Generate a cryptographically secure master key.

    Default: 32 bytes (256 bits).
    """
    if length < 32:
        raise ValueError("Master key must be at least 32 bytes")

    return secrets.token_bytes(length)


def generate_salt(length: int = 32) -> bytes:
    """Generate a random salt for HKDF."""
    if length < 16:
        raise ValueError("Salt must be at least 16 bytes")

    return secrets.token_bytes(length)
