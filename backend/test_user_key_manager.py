
import pytest

from app.services.user_key_manager import (
    generate_user_keypair,
    generate_user_signing_keypair,
    protect_private_key,
    unlock_private_key,
    protect_signing_private_key,
    unlock_signing_private_key,
)


TEST_PASSWORD = "TestPassword123"


def test_ml_kem_private_key_protection():
    public_key, private_key = generate_user_keypair()

    package = protect_private_key(private_key, TEST_PASSWORD)
    unlocked_key = unlock_private_key(package, TEST_PASSWORD)

    assert len(public_key) == 1184
    assert unlocked_key == private_key


def test_ml_dsa_signing_key_protection():
    public_key, private_key = generate_user_signing_keypair()

    package = protect_signing_private_key(
        private_key, TEST_PASSWORD
    )
    unlocked_key = unlock_signing_private_key(
        package, TEST_PASSWORD
    )

    assert len(public_key) == 1952
    assert unlocked_key == private_key


def test_wrong_password_rejected_for_kem():
    _, private_key = generate_user_keypair()
    package = protect_private_key(private_key, TEST_PASSWORD)

    with pytest.raises(ValueError):
        unlock_private_key(package, "WrongPassword123")


def test_wrong_password_rejected_for_dsa():
    _, private_key = generate_user_signing_keypair()
    package = protect_signing_private_key(
        private_key, TEST_PASSWORD
    )

    with pytest.raises(ValueError):
        unlock_signing_private_key(
            package, "WrongPassword123"
        )


def test_kem_package_cannot_unlock_as_dsa():
    _, private_key = generate_user_keypair()
    package = protect_private_key(private_key, TEST_PASSWORD)

    with pytest.raises(ValueError):
        unlock_signing_private_key(package, TEST_PASSWORD)


def test_dsa_package_cannot_unlock_as_kem():
    _, private_key = generate_user_signing_keypair()
    package = protect_signing_private_key(
        private_key, TEST_PASSWORD
    )

    with pytest.raises(ValueError):
        unlock_private_key(package, TEST_PASSWORD)
