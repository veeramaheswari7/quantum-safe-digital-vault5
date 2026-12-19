
import sys
from pathlib import Path

# Add the project root to Python's module search path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from vault_crypto.post_quantum.ml_kem import (
    generate_ml_kem_keypair,
    encapsulate_shared_secret,
    decapsulate_shared_secret,
    PUBLIC_KEY_SIZE,
    PRIVATE_KEY_SEED_SIZE,
    CIPHERTEXT_SIZE,
    SHARED_SECRET_SIZE,
)


def test_ml_kem_key_generation():
    public_key, private_key = generate_ml_kem_keypair()

    assert len(public_key) == PUBLIC_KEY_SIZE
    assert len(private_key) == PRIVATE_KEY_SEED_SIZE

    print("ML-KEM-768 key generation: PASSED")

    return public_key, private_key


def test_encapsulation_and_decapsulation(public_key, private_key):
    sender_secret, ciphertext = encapsulate_shared_secret(public_key)

    assert len(ciphertext) == CIPHERTEXT_SIZE
    assert len(sender_secret) == SHARED_SECRET_SIZE

    receiver_secret = decapsulate_shared_secret(
        private_key,
        ciphertext,
    )

    assert sender_secret == receiver_secret

    print("ML-KEM-768 encapsulation: PASSED")
    print("ML-KEM-768 decapsulation: PASSED")
    print("Shared secret verification: PASSED")


def test_invalid_public_key():
    try:
        encapsulate_shared_secret(b"invalid")
        raise AssertionError("Invalid public key was accepted")
    except ValueError:
        print("Invalid public key validation: PASSED")


if __name__ == "__main__":
    print("Starting ML-KEM-768 tests...\n")

    public_key, private_key = test_ml_kem_key_generation()

    test_encapsulation_and_decapsulation(public_key, private_key)

    test_invalid_public_key()

    print("\nAll ML-KEM-768 tests passed!")
