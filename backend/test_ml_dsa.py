
import pytest

from vault_crypto.post_quantum.ml_dsa import (
    generate_ml_dsa_keypair,
    sign_document,
    verify_document_signature,
)


def test_ml_dsa_key_generation():
    public_key, private_key = generate_ml_dsa_keypair()

    assert len(public_key) == 1952
    assert len(private_key) == 32


def test_valid_document_signature():
    public_key, private_key = generate_ml_dsa_keypair()
    document = b"Quantum Safe Digital Vault document"

    signature = sign_document(document, private_key)

    assert len(signature) == 3309
    assert verify_document_signature(
        document, signature, public_key
    ) is True


def test_modified_document_signature():
    public_key, private_key = generate_ml_dsa_keypair()
    document = b"Original document"

    signature = sign_document(document, private_key)

    modified_document = b"Modified document"

    assert verify_document_signature(
        modified_document, signature, public_key
    ) is False


def test_wrong_public_key():
    public_key, private_key = generate_ml_dsa_keypair()
    wrong_public_key, _ = generate_ml_dsa_keypair()

    document = b"Quantum Safe Digital Vault"
    signature = sign_document(document, private_key)

    assert verify_document_signature(
        document, signature, wrong_public_key
    ) is False


def test_invalid_private_key_size():
    with pytest.raises(ValueError):
        sign_document(b"Test document", b"invalid")


def test_invalid_public_key_size():
    with pytest.raises(ValueError):
        verify_document_signature(
            b"Test document",
            b"x" * 3309,
            b"invalid",
        )
