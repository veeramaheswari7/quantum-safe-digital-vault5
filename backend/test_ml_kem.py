
import sys
from pathlib import Path

import pytest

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


# --------------------------------------------------
# PYTEST FIXTURE
# --------------------------------------------------

@pytest.fixture
def keypair():
    """Generate an ML-KEM-768 keypair for tests."""
    return generate_ml_kem_keypair()


# --------------------------------------------------
# TEST 1: KEY GENERATION
# --------------------------------------------------

def test_ml_kem_key_generation(keypair):
    public_key, private_key = keypair

    assert len(public_key) == PUBLIC_KEY_SIZE
    assert len(private_key) == PRIVATE_KEY_SEED_SIZE

    print("ML-KEM-768 key generation: PASSED")


# --------------------------------------------------
# TEST 2: ENCAPSULATION AND DECAPSULATION
# --------------------------------------------------

def test_encapsulation_and_decapsulation(keypair):
    public_key, private_key = keypair

    sender_secret, ciphertext = encapsulate_shared_secret(
        public_key
    )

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


# --------------------------------------------------
# TEST 3: INVALID PUBLIC KEY
# --------------------------------------------------

def test_invalid_public_key():
    with pytest.raises(ValueError):
        encapsulate_shared_secret(b"invalid")

    print("Invalid public key validation: PASSED")


# --------------------------------------------------
# RUN TESTS DIRECTLY
# --------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
