
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.errors import PyMongoError

from app.api.security import get_current_user
from app.database.connection import database

router = APIRouter(
    prefix="/api/activity-logs",
    tags=["Activity Logs"]
)

activity_collection = database["activity_logs"]


def safe_activity_details(details):
    """
    Return only approved, non-sensitive activity metadata.
    Prevent passwords, tokens, private keys, and recovery secrets
    from being exposed through the activity logs API.
    """
    allowed_fields = {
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

    if not isinstance(details, dict):
        return {}

    return {
        key: value
        for key, value in details.items()
        if key in allowed_fields
        and (
            isinstance(value, (str, int, float, bool))
            or value is None
        )
    }


@router.get("/")
def get_activity_logs(
    category: str | None = Query(
        default=None,
        max_length=50
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=100
    ),
    skip: int = Query(
        default=0,
        ge=0
    ),
    current_user: dict = Depends(get_current_user)
):
    try:
        user_id = current_user["_id"]

        # Always restrict results to the authenticated user.
        query = {
            "user_id": user_id
        }

        # Optional category filtering.
        if category and category.strip():
            query["category"] = category.strip().lower()

        # Total number of matching records.
        total = activity_collection.count_documents(query)

        # Fetch activity records with newest entries first.
        cursor = (
            activity_collection
            .find(
                query,
                {
                    "user_id": 0
                }
            )
            .sort([
                ("created_at", -1),
                ("_id", -1)
            ])
            .skip(skip)
            .limit(limit)
        )

        activities = []

        for activity in cursor:
            activities.append({
                "id": str(activity["_id"]),
                "event": activity.get(
                    "event",
                    "Unknown activity"
                ),
                "category": activity.get(
                    "category",
                    "general"
                ),
                "details": safe_activity_details(
                    activity.get("details", {})
                ),
                "created_at": activity.get("created_at")
            })

        # Get categories belonging only to this user.
        categories = activity_collection.distinct(
            "category",
            {
                "user_id": user_id
            }
        )

        return {
            "activities": activities,
            "pagination": {
                "total": total,
                "limit": limit,
                "skip": skip,
                "has_more": skip + len(activities) < total
            },
            "categories": sorted(
                category
                for category in categories
                if isinstance(category, str)
            ),
            "generated_at": datetime.now(UTC)
        }

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve activity logs"
        ) from None

    except KeyError:
        raise HTTPException(
            status_code=401,
            detail="Invalid authenticated user"
        ) from None
