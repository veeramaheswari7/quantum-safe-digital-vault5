
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi import HTTPException
from pwdlib import PasswordHash

from app.api import users


password_hash = PasswordHash.recommended()


class FakeUsersCollection:
    def __init__(self, user):
        self.user = user

    def find_one(self, query):
        if query.get("_id") == self.user["_id"]:
            return self.user.copy()
        return None

    def update_one(self, query, update):
        if query.get("_id") != self.user["_id"]:
            return type("Result", (), {"modified_count": 0})()

        if (
            "ml_kem_public_key" in self.user
            or "encrypted_private_key" in self.user
        ):
            return type("Result", (), {"modified_count": 0})()

        self.user.update(update["$set"])

        return type("Result", (), {"modified_count": 1})()


@pytest.fixture
def old_user():
    return {
        "_id": "test-user-123",
        "name": "Test User",
        "email": "olduser@example.com",
        "password": password_hash.hash("CorrectPassword123"),
    }


@pytest.fixture
def setup_migration(monkeypatch, old_user):
    collection = FakeUsersCollection(old_user)

    monkeypatch.setattr(
        users,
        "users_collection",
        collection
    )

    monkeypatch.setattr(
        users,
        "generate_user_keypair",
        lambda: (b"test-public-key", b"test-private-key")
    )

    monkeypatch.setattr(
        users,
        "protect_private_key",
        lambda private_key, password: {
            "encrypted_private_key": b"test-encrypted-private-key"
        }
    )

    return collection


def test_successful_key_migration(setup_migration):
    collection = setup_migration

    response = users.migrate_existing_user_keys(
        users.KeyMigrationRequest(
            password="CorrectPassword123"
        ),
        current_user={"_id": "test-user-123"}
    )

    assert response["key_algorithm"] == "ML-KEM-768"
    assert response["key_generation"] == "successful"
    assert "ml_kem_public_key" in collection.user
    assert "encrypted_private_key" in collection.user
    assert collection.user["_id"] == "test-user-123"

    print("Successful key migration: PASSED")


def test_wrong_password_rejected(setup_migration):
    with pytest.raises(HTTPException) as error:
        users.migrate_existing_user_keys(
            users.KeyMigrationRequest(
                password="WrongPassword123"
            ),
            current_user={"_id": "test-user-123"}
        )

    assert error.value.status_code == 401
    print("Wrong password rejection: PASSED")


def test_repeated_migration_rejected(setup_migration):
    collection = setup_migration

    collection.user["ml_kem_public_key"] = b"existing-public-key"
    collection.user["encrypted_private_key"] = {
        "encrypted_private_key": b"existing-encrypted-key"
    }

    with pytest.raises(HTTPException) as error:
        users.migrate_existing_user_keys(
            users.KeyMigrationRequest(
                password="CorrectPassword123"
            ),
            current_user={"_id": "test-user-123"}
        )

    assert error.value.status_code == 409
    print("Repeated migration rejection: PASSED")


def test_user_id_preserved(setup_migration):
    collection = setup_migration
    original_id = collection.user["_id"]

    users.migrate_existing_user_keys(
        users.KeyMigrationRequest(
            password="CorrectPassword123"
        ),
        current_user={"_id": original_id}
    )

    assert collection.user["_id"] == original_id
    print("Existing user ID preservation: PASSED")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
