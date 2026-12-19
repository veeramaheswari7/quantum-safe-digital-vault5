
import os

from app.services.encryption import HKDF_MASTER_SECRET


def load_master_key(version: str) -> bytes:
    """
    Load a master key using its version identifier.

    Environment variable examples:
        HKDF_MASTER_SECRET_V1
        HKDF_MASTER_SECRET_V2
    """

    if not isinstance(version, str) or not version.isdigit():
        raise ValueError("Invalid master key version")

    env_variable = f"HKDF_MASTER_SECRET_V{version}"

    # Version 1 supports the existing environment variable.
    if version == "1":
        encoded_key = (
            os.getenv(env_variable)
            or HKDF_MASTER_SECRET
        )
    else:
        encoded_key = os.getenv(env_variable)

    if not encoded_key:
        raise RuntimeError(
            f"Master key for version {version} is not configured"
        )

    try:
        master_key = bytes.fromhex(encoded_key)
    except ValueError as exc:
        raise ValueError(
            f"Master key version {version} must be hexadecimal"
        ) from exc

    if len(master_key) != 32:
        raise ValueError(
            "Master key must contain exactly 32 bytes"
        )

    return master_key


def get_current_key_version() -> str:
    """Return the currently configured master key version."""

    version = os.getenv("HKDF_KEY_VERSION", "1")

    if not version.isdigit():
        raise ValueError("Invalid current master key version")

    return version


def get_current_master_key() -> bytes:
    """Return the currently active master key."""

    return load_master_key(get_current_key_version())
