
import copy
import hashlib
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from bson import ObjectId
from fastapi import HTTPException
from fastapi.testclient import TestClient
from fastapi.security import HTTPAuthorizationCredentials

from app.main import app
from app.api import auth, security
from app.api.security import get_current_user


# --------------------------------------------------
# FAKE MONGODB COLLECTION
# --------------------------------------------------

class FakeCollection:

    def __init__(self, record=None):
        self.record = copy.deepcopy(record)

    def find_one(self, query, projection=None):
        if not self._matches(self.record, query):
            return None

        result = copy.deepcopy(self.record)

        if projection:
            included = {
                key for key, value in projection.items()
                if value
            }

            if included:
                result = {
                    key: value
                    for key, value in result.items()
                    if key in included or key == "_id"
                }

        return result

    def update_one(self, query, update):

        if not self._matches(self.record, query):
            return type(
                "UpdateResult",
                (),
                {"modified_count": 0}
            )()

        # Support MongoDB aggregation-pipeline updates.
        if isinstance(update, list):

            for stage in update:

                set_values = stage.get("$set", {})

                # Evaluate each stage against the current document.
                evaluated_values = {
                    key: self._evaluate(expression, self.record)
                    for key, expression in set_values.items()
                }

                self.record.update(evaluated_values)

        else:

            for key, value in update.get("$set", {}).items():
                self.record[key] = copy.deepcopy(value)

            for key, value in update.get("$inc", {}).items():
                self.record[key] = self.record.get(key, 0) + value

        return type(
            "UpdateResult",
            (),
            {"modified_count": 1}
        )()

    def _evaluate(self, expression, record):

        if isinstance(expression, dict):

            if "$literal" in expression:
                return copy.deepcopy(expression["$literal"])

            if "$add" in expression:
                return sum(
                    self._evaluate(item, record)
                    for item in expression["$add"]
                )

            if "$ifNull" in expression:
                value = self._evaluate(
                    expression["$ifNull"][0],
                    record
                )

                if value is None:
                    return self._evaluate(
                        expression["$ifNull"][1],
                        record
                    )

                return value

            if "$gte" in expression:
                values = expression["$gte"]

                first = self._evaluate(values[0], record)
                second = self._evaluate(values[1], record)

                return first >= second

            if "$cond" in expression:
                condition, true_value, false_value = (
                    expression["$cond"]
                )

                if self._evaluate(condition, record):
                    return self._evaluate(true_value, record)

                return self._evaluate(false_value, record)

        if isinstance(expression, str) and expression.startswith("$"):
            return record.get(expression[1:])

        return copy.deepcopy(expression)

    def _matches(self, record, query):

        if record is None:
            return False

        for key, expected in query.items():

            if key == "$or":

                if not any(
                    self._matches(record, condition)
                    for condition in expected
                ):
                    return False

                continue

            if key == "$and":

                if not all(
                    self._matches(record, condition)
                    for condition in expected
                ):
                    return False

                continue

            actual = record.get(key)

            if isinstance(expected, dict):

                if "$exists" in expected:
                    exists = key in record

                    if exists != expected["$exists"]:
                        return False

                if "$lte" in expected:

                    if actual is None or actual > expected["$lte"]:
                        return False

                continue

            if actual != expected:
                return False

        return True


# --------------------------------------------------
# TEST FIXTURE
# --------------------------------------------------

@pytest.fixture
def recovery_environment(monkeypatch):

    user_id = ObjectId()

    stored_password = auth.password_hash.hash(
        "old-login-password"
    )

    user_record = {
        "_id": user_id,
        "name": "Test User",
        "email": "test@example.com",
        "password": stored_password,

        "token_version": 0,

        "account_recovery_code_hash": None,
        "account_recovery_version": 0,
        "account_recovery_failed_attempts": 0,
        "account_recovery_locked_until": None
    }

    current_user = {
        "_id": user_id,
        "email": "test@example.com"
    }

    users = FakeCollection(user_record)

    monkeypatch.setattr(
        auth,
        "users_collection",
        users
    )

    monkeypatch.setattr(
        security,
        "users_collection",
        users
    )

    app.dependency_overrides[get_current_user] = (
        lambda: current_user
    )

    client = TestClient(app)

    yield {
        "client": client,
        "users": users,
        "user": current_user,
        "record": user_record
    }

    app.dependency_overrides.clear()


# --------------------------------------------------
# TEST 1: SET UP ACCOUNT RECOVERY
# --------------------------------------------------

def test_setup_account_recovery(recovery_environment):

    env = recovery_environment

    response = env["client"].post(
        "/api/auth/setup-account-recovery",
        json={
            "current_password": "old-login-password"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert "account_recovery_code" in result

    recovery_code = result["account_recovery_code"]

    stored_hash = env["users"].record[
        "account_recovery_code_hash"
    ]

    assert stored_hash is not None

    assert stored_hash == hashlib.sha256(
        recovery_code.encode("utf-8")
    ).hexdigest()

    assert stored_hash != recovery_code

    assert env["users"].record[
        "account_recovery_version"
    ] == 1


# --------------------------------------------------
# TEST 2: REJECT INCORRECT CURRENT PASSWORD
# --------------------------------------------------

def test_setup_recovery_rejects_wrong_password(
    recovery_environment
):

    env = recovery_environment

    response = env["client"].post(
        "/api/auth/setup-account-recovery",
        json={
            "current_password": "incorrect-password"
        }
    )

    assert response.status_code == 401

    assert (
        env["users"].record["account_recovery_code_hash"]
        is None
    )


# --------------------------------------------------
# TEST 3: REJECT INCORRECT RECOVERY CODE
# --------------------------------------------------

def test_recover_login_rejects_wrong_code(
    recovery_environment
):

    env = recovery_environment

    setup_response = env["client"].post(
        "/api/auth/setup-account-recovery",
        json={
            "current_password": "old-login-password"
        }
    )

    assert setup_response.status_code == 200

    response = env["client"].post(
        "/api/auth/recover-login",
        json={
            "email": "test@example.com",
            "recovery_code": "incorrect-code",
            "new_password": "new-login-password"
        }
    )

    assert response.status_code == 400

    assert auth.password_hash.verify(
        "old-login-password",
        env["users"].record["password"]
    )

    assert env["users"].record[
        "account_recovery_failed_attempts"
    ] == 1


# --------------------------------------------------
# TEST 4: SUCCESSFUL LOGIN PASSWORD RESET
# --------------------------------------------------

def test_recover_login_success(recovery_environment):

    env = recovery_environment

    setup_response = env["client"].post(
        "/api/auth/setup-account-recovery",
        json={
            "current_password": "old-login-password"
        }
    )

    old_recovery_code = setup_response.json()[
        "account_recovery_code"
    ]

    response = env["client"].post(
        "/api/auth/recover-login",
        json={
            "email": "test@example.com",
            "recovery_code": old_recovery_code,
            "new_password": "new-login-password"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["message"] == (
        "Login password reset successfully"
    )

    assert auth.password_hash.verify(
        "new-login-password",
        env["users"].record["password"]
    )

    assert not auth.password_hash.verify(
        "old-login-password",
        env["users"].record["password"]
    )

    assert env["users"].record["token_version"] == 1

    assert env["users"].record[
        "account_recovery_version"
    ] == 2

    assert result["account_recovery_code"] != old_recovery_code

    assert env["users"].record[
        "account_recovery_failed_attempts"
    ] == 0

    assert env["users"].record[
        "account_recovery_locked_until"
    ] is None


# --------------------------------------------------
# TEST 5: OLD RECOVERY CODE CANNOT BE REUSED
# --------------------------------------------------

def test_old_recovery_code_cannot_be_reused(
    recovery_environment
):

    env = recovery_environment

    setup_response = env["client"].post(
        "/api/auth/setup-account-recovery",
        json={
            "current_password": "old-login-password"
        }
    )

    old_code = setup_response.json()[
        "account_recovery_code"
    ]

    first_reset = env["client"].post(
        "/api/auth/recover-login",
        json={
            "email": "test@example.com",
            "recovery_code": old_code,
            "new_password": "new-login-password"
        }
    )

    assert first_reset.status_code == 200

    second_reset = env["client"].post(
        "/api/auth/recover-login",
        json={
            "email": "test@example.com",
            "recovery_code": old_code,
            "new_password": "another-password"
        }
    )

    assert second_reset.status_code == 400


# --------------------------------------------------
# TEST 6: RECOVERY CODE ROTATION
# --------------------------------------------------

def test_new_recovery_code_works_after_rotation(
    recovery_environment
):

    env = recovery_environment

    setup_response = env["client"].post(
        "/api/auth/setup-account-recovery",
        json={
            "current_password": "old-login-password"
        }
    )

    old_code = setup_response.json()[
        "account_recovery_code"
    ]

    first_reset = env["client"].post(
        "/api/auth/recover-login",
        json={
            "email": "test@example.com",
            "recovery_code": old_code,
            "new_password": "new-login-password"
        }
    )

    assert first_reset.status_code == 200

    new_code = first_reset.json()[
        "account_recovery_code"
    ]

    second_reset = env["client"].post(
        "/api/auth/recover-login",
        json={
            "email": "test@example.com",
            "recovery_code": new_code,
            "new_password": "another-password"
        }
    )

    assert second_reset.status_code == 200

    assert auth.password_hash.verify(
        "another-password",
        env["users"].record["password"]
    )


# --------------------------------------------------
# TEST 7: INVALIDATE OLD JWT TOKENS
# --------------------------------------------------

def test_old_jwt_token_invalidated_after_password_reset(
    recovery_environment
):

    env = recovery_environment

    old_token = jwt.encode(
        {
            "sub": str(env["user"]["_id"]),
            "email": "test@example.com",
            "ver": 0,
            "exp": datetime.now(timezone.utc)
                  + timedelta(minutes=30)
        },
        security.JWT_SECRET_KEY,
        algorithm=security.JWT_ALGORITHM
    )

    setup_response = env["client"].post(
        "/api/auth/setup-account-recovery",
        json={
            "current_password": "old-login-password"
        }
    )

    recovery_code = setup_response.json()[
        "account_recovery_code"
    ]

    reset_response = env["client"].post(
        "/api/auth/recover-login",
        json={
            "email": "test@example.com",
            "recovery_code": recovery_code,
            "new_password": "new-login-password"
        }
    )

    assert reset_response.status_code == 200

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=old_token
    )

    with pytest.raises(HTTPException) as error:
        get_current_user(credentials=credentials)

    assert error.value.status_code == 401

    assert error.value.detail == (
        "Your session is no longer valid. Please log in again."
    )


# --------------------------------------------------
# TEST 8: ACCOUNT LOCKOUT AFTER FAILED ATTEMPTS
# --------------------------------------------------

def test_account_recovery_lockout(recovery_environment):

    env = recovery_environment

    setup_response = env["client"].post(
        "/api/auth/setup-account-recovery",
        json={
            "current_password": "old-login-password"
        }
    )

    assert setup_response.status_code == 200

    for _ in range(5):

        response = env["client"].post(
            "/api/auth/recover-login",
            json={
                "email": "test@example.com",
                "recovery_code": "wrong-recovery-code",
                "new_password": "new-login-password"
            }
        )

        assert response.status_code == 400

    assert env["users"].record[
        "account_recovery_failed_attempts"
    ] == 5

    locked_until = env["users"].record[
        "account_recovery_locked_until"
    ]

    assert locked_until is not None
    assert locked_until > datetime.now(timezone.utc)

    # Another incorrect attempt must not increase the count.
    extra_attempt = env["client"].post(
        "/api/auth/recover-login",
        json={
            "email": "test@example.com",
            "recovery_code": "wrong-recovery-code",
            "new_password": "new-login-password"
        }
    )

    assert extra_attempt.status_code == 400

    assert env["users"].record[
        "account_recovery_failed_attempts"
    ] == 5

    # Even the correct code must be rejected during lockout.
    correct_code = setup_response.json()[
        "account_recovery_code"
    ]

    locked_response = env["client"].post(
        "/api/auth/recover-login",
        json={
            "email": "test@example.com",
            "recovery_code": correct_code,
            "new_password": "new-login-password"
        }
    )

    assert locked_response.status_code == 400


# --------------------------------------------------
# TEST 9: SUPPORT LEGACY USERS
# --------------------------------------------------

def test_setup_recovery_for_legacy_user(
    recovery_environment
):

    env = recovery_environment

    # Simulate an older user record without this field.
    env["users"].record.pop("account_recovery_version")

    response = env["client"].post(
        "/api/auth/setup-account-recovery",
        json={
            "current_password": "old-login-password"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert "account_recovery_code" in result

    assert env["users"].record[
        "account_recovery_version"
    ] == 1

    assert env["users"].record[
        "account_recovery_code_hash"
    ] == hashlib.sha256(
        result["account_recovery_code"].encode("utf-8")
    ).hexdigest()
