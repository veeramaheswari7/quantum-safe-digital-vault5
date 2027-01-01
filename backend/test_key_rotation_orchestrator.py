
from app.services.key_rotation_orchestrator import (
    prepare_master_key_rotation,
)


def test_prepare_master_key_rotation():
    rotation = prepare_master_key_rotation()

    assert rotation["status"] == "prepared"
    assert rotation["activated"] is False

    assert len(rotation["old_key"]) == 32
    assert len(rotation["new_key"]) == 32

    assert rotation["old_key"] != rotation["new_key"]

    assert rotation["new_key_version"] == str(
        int(rotation["old_key_version"]) + 1
    )

    print("Old key validation: PASSED")
    print("New key generation: PASSED")
    print("Key version validation: PASSED")
    print("New key not activated: PASSED")
    print("Master key preparation: PASSED")


if __name__ == "__main__":
    test_prepare_master_key_rotation()
