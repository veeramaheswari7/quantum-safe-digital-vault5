
import logging
from datetime import UTC, datetime
from typing import Any

from app.database.connection import get_collection

logger = logging.getLogger(__name__)

MAX_EVENT_LENGTH = 100
MAX_CATEGORY_LENGTH = 100
MAX_STRING_LENGTH = 256

ALLOWED_DETAIL_FIELDS = {
    "document_id",
    "filename",
    "file_type",
    "encryption_version",
    "encryption_algorithm",
    "signature_algorithm",
    "key_version",
    "signing_key_version",
    "recovery_type",
    "result",
    "reason",
}

NUMERIC_DETAIL_FIELDS = {
    "encryption_version",
    "key_version",
    "signing_key_version",
}

STRING_DETAIL_FIELDS = {
    "document_id",
    "filename",
    "file_type",
    "encryption_algorithm",
    "signature_algorithm",
    "recovery_type",
    "result",
    "reason",
}


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def _safe_string(
    value: str,
    max_length: int = MAX_STRING_LENGTH,
) -> str | None:
    """Validate and normalize a metadata string."""

    if not isinstance(value, str):
        return None

    value = value.strip()

    if not value or len(value) > max_length:
        return None

    # Reject control characters to prevent log injection.
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        return None

    return value


def _safe_details(details: dict | None) -> dict:
    """
    Allow only approved, bounded metadata fields.

    Arbitrary objects, nested structures and unexpected
    values are excluded from activity logs.
    """

    if not isinstance(details, dict):
        return {}

    safe = {}

    for key, value in details.items():
        if not isinstance(key, str):
            continue

        if key not in ALLOWED_DETAIL_FIELDS:
            continue

        if key in STRING_DETAIL_FIELDS:
            safe_value = _safe_string(value)

            if safe_value is not None:
                safe[key] = safe_value

        elif (
            key in NUMERIC_DETAIL_FIELDS
            and type(value) is int
            and value >= 0
        ):
            safe[key] = value

    return safe


def log_activity(
    user_id: Any,
    event: str,
    category: str,
    details: dict | None = None,
) -> bool:
    """
    Record an authenticated user's activity.

    Logging is best-effort: a logging failure must not
    interrupt an otherwise successful vault operation.
    """

    if user_id is None:
        logger.warning("Activity log skipped: missing user ID")
        return False

    # Reject complex or empty user identifiers.
    if isinstance(user_id, (dict, list, tuple, set, bytes)):
        logger.warning("Activity log skipped: invalid user ID")
        return False

    if isinstance(user_id, str) and not user_id.strip():
        logger.warning("Activity log skipped: empty user ID")
        return False

    safe_event = _safe_string(event, MAX_EVENT_LENGTH)
    safe_category = _safe_string(category, MAX_CATEGORY_LENGTH)

    if safe_event is None:
        logger.warning("Activity log skipped: invalid event")
        return False

    if safe_category is None:
        logger.warning("Activity log skipped: invalid category")
        return False

    try:
        activity = {
            "user_id": user_id,
            "event": safe_event,
            "category": safe_category,
            "details": _safe_details(details),
            "created_at": utc_now(),
        }

        get_collection("activity_logs").insert_one(activity)

        return True

    except Exception:
        # Activity logging must not interrupt vault operations.
        logger.exception("Unable to save activity log")
        return False
