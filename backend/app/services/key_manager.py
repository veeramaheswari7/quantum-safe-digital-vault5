
import os

from app.services.encryption import HKDF_MASTER_SECRET


def load_master_key(version: str) -> bytes:
    """Load a 32-byte master key for a specific version."""

    if (
        not isinstance(version, str)
        or not version.isdigit()
        or int(version) < 1
    ):
        raise TypeError("Invalid master key version")

    normalized_version = str(int(version))
    env_variable = f"HKDF_MASTER_SECRET_V{normalized_version}"

    if normalized_version == "1":
        encoded_key = (
            os.getenv(env_variable)
            or HKDF_MASTER_SECRET
        )
    else:
        encoded_key = os.getenv(env_variable)

    if not encoded_key or not encoded_key.strip():
        raise RuntimeError(
            f"Master key for version {normalized_version} "
            "is not configured"
        )

    try:
        master_key = bytes.fromhex(encoded_key)
    except ValueError as exc:
        raise ValueError(
            f"Master key version {normalized_version} "
            "must be hexadecimal"
        ) from exc

    if len(master_key) != 32:
        raise ValueError(
            "Master key must contain exactly 32 bytes"
        )

    return master_key


def get_current_key_version() -> str:
    """Return the configured active master-key version."""

    version = os.getenv("HKDF_KEY_VERSION", "1")

    if (
        not isinstance(version, str)
        or not version.isdigit()
        or int(version) < 1
    ):
        raise ValueError("Invalid current master key version")

    return str(int(version))


def get_current_master_key() -> bytes:
    """Load the currently active master key."""

    return load_master_key(get_current_key_version())
