
import os
import base64


def store_master_key(key: bytes, env_variable: str = "HKDF_MASTER_SECRET"):
    """
    Store a master key in an environment variable.

    Note: This updates the current process environment only.
    For persistent storage, use a secure secret manager.
    """
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("A master key of at least 32 bytes is required")

    encoded_key = base64.b64encode(key).decode("utf-8")
    os.environ[env_variable] = encoded_key


def load_master_key(env_variable: str = "HKDF_MASTER_SECRET") -> bytes:
    """Load and decode a master key from an environment variable."""
    encoded_key = os.getenv(env_variable)

    if not encoded_key:
        raise ValueError(f"{env_variable} is not configured")

    try:
        key = base64.b64decode(encoded_key, validate=True)
    except Exception as exc:
        raise ValueError("Invalid master key encoding") from exc

    if len(key) < 32:
        raise ValueError("Stored master key is invalid")

    return key
