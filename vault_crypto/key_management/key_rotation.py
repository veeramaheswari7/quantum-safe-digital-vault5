
from vault_crypto.key_management.key_generation import generate_master_key


def rotate_master_key(current_key: bytes) -> tuple[bytes, bytes]:
    """
    Generate a new master key for key rotation.

    Returns:
        old_key: Existing master key.
        new_key: Newly generated master key.

    The old key must be retained until all documents
    encrypted with it have been successfully migrated.
    """
    if not isinstance(current_key, bytes) or len(current_key) != 32:
        raise ValueError("Current master key must be exactly 32 bytes")

    new_key = generate_master_key()

    if new_key == current_key:
        raise RuntimeError("New key unexpectedly matches the old key")

    return current_key, new_key
