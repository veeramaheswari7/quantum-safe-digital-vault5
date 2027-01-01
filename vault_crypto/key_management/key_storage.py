
import os


def store_master_key(
    key: bytes,
    env_variable: str = "HKDF_MASTER_SECRET"
):
    """
    Store a 256-bit master key in the current
    Python process environment using hexadecimal encoding.
    """

    if not isinstance(key, bytes) or len(key) != 32:
        raise ValueError(
            "Master key must contain exactly 32 bytes"
        )

    os.environ[env_variable] = key.hex()


def load_master_key(
    env_variable: str = "HKDF_MASTER_SECRET"
) -> bytes:
    """
    Load a 256-bit master key from an environment variable.
    """

    encoded_key = os.getenv(env_variable)

    if not encoded_key:
        raise ValueError(
            f"{env_variable} is not configured"
        )

    try:
        key = bytes.fromhex(encoded_key)
    except ValueError as exc:
        raise ValueError(
            "Invalid hexadecimal master key"
        ) from exc

    if len(key) != 32:
        raise ValueError(
            "Master key must contain exactly 32 bytes"
        )

    return key
