
import pytest
from cryptography.exceptions import InvalidTag

from vault_crypto.post_quantum.ml_kem import generate_ml_kem_keypair
from vault_crypto.hybrid.hybrid_encryption import (
    encrypt_hybrid,
    decrypt_hybrid,
)


def test_hybrid_encryption_decryption():
    public_key, private_key = generate_ml_kem_keypair()
    plaintext = b"Quantum Safe Digital Vault Test"

    encrypted_package = encrypt_hybrid(plaintext, public_key)
    decrypted_data = decrypt_hybrid(encrypted_package, private_key)

    assert decrypted_data == plaintext


def test_metadata_tampering():
    public_key, private_key = generate_ml_kem_keypair()
    plaintext = b"Test metadata tampering"

    encrypted_package = encrypt_hybrid(plaintext, public_key)

    tampered_package = encrypted_package.copy()
    tampered_package["salt"] = (
        bytes([tampered_package["salt"][0] ^ 1])
        + tampered_package["salt"][1:]
    )

    with pytest.raises(InvalidTag):
        decrypt_hybrid(tampered_package, private_key)


def test_wrong_private_key():
    public_key, _ = generate_ml_kem_keypair()
    _, wrong_private_key = generate_ml_kem_keypair()

    plaintext = b"Test wrong private key"
    encrypted_package = encrypt_hybrid(plaintext, public_key)

    with pytest.raises(InvalidTag):
        decrypt_hybrid(encrypted_package, wrong_private_key)
