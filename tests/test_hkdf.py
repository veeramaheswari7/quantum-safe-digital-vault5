
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.services.encryption import (
    encrypt_file,
    encrypt_file_v2,
    decrypt_file
)


def test_encryption_v1():
    original = b"Quantum Safe Vault - Version 1"

    encrypted = encrypt_file(original)

    decrypted = decrypt_file(
        encrypted["nonce"],
        encrypted["encrypted_data"],
        encryption_version=1
    )

    assert decrypted == original
    print("Version 1 AES-256-GCM: PASSED")


def test_encryption_v2():
    original = b"Quantum Safe Vault - Version 2"

    encrypted = encrypt_file_v2(original)

    decrypted = decrypt_file(
        encrypted["nonce"],
        encrypted["encrypted_data"],
        encryption_version=2,
        salt=encrypted["salt"]
    )

    assert decrypted == original
    print("Version 2 HKDF + AES-256-GCM: PASSED")


if __name__ == "__main__":
    test_encryption_v1()
    test_encryption_v2()
    print("All encryption tests passed!")
