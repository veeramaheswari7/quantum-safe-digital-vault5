
import pytest

from app.database.connection import check_database_connection, database


def test_mongodb_connection():
    """Verify that MongoDB Atlas is reachable."""
    try:
        check_database_connection()
    except Exception as error:
        pytest.fail(f"MongoDB connection failed: {error}")

    assert database is not None
    assert database.name

    print("MongoDB Atlas connected successfully!")
    print("Database name:", database.name)
