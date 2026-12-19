
import sys
from pathlib import Path

# Add project root to Python import path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from cryptography.exceptions import InvalidTag

from vault_crypto.post_quantum.ml_kem import (
    generate_ml_kem_keypair,
)

from vault_crypto.hybrid.hybrid_encryption import (
    encrypt_hybrid,
    decrypt_hybrid,
)


def test_hybrid_encryption_decryption():
    public_key, private_key = generate_ml_kem_keypair()

    original_data = (
        b"Quantum-Safe Digital Vault - "
        b"Hybrid Encryption Test"
    )

    encrypted_package = encrypt_hybrid(
        original_data,
        public_key,
    )

    decrypted_data = decrypt_hybrid(
        encrypted_package,
        private_key,
    )

    assert decrypted_data == original_data

    print("Hybrid encryption: PASSED")
    print("Hybrid decryption: PASSED")
    print("Plaintext verification: PASSED")

    return encrypted_package, private_key


def test_metadata_tampering(encrypted_package, private_key):
    tampered_package = encrypted_package.copy()

    modified_salt = bytearray(tampered_package["salt"])
    modified_salt[0] ^= 1
    tampered_package["salt"] = bytes(modified_salt)

    try:
        decrypt_hybrid(tampered_package, private_key)
        raise AssertionError("Tampered metadata was accepted")
    except InvalidTag:
        print("Metadata tampering detection: PASSED")


def test_wrong_private_key(encrypted_package):
    _, wrong_private_key = generate_ml_kem_keypair()

    try:
        decrypt_hybrid(encrypted_package, wrong_private_key)
        raise AssertionError("Wrong private key was accepted")
    except InvalidTag:
        print("Wrong private key detection: PASSED")


if __name__ == "__main__":
    print("Starting hybrid encryption tests...\n")

    package, private_key = test_hybrid_encryption_decryption()

    test_metadata_tampering(package, private_key)

    test_wrong_private_key(package)

    print("\nAll hybrid encryption tests passed!")
