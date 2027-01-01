
import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

# ==========================================
# LOAD ENVIRONMENT VARIABLES
# ==========================================

BACKEND_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BACKEND_DIR / ".env")

MONGODB_URI = os.getenv("MONGODB_URI")

# Support both existing database variable names.
DATABASE_NAME = (
    os.getenv("DATABASE_NAME")
    or os.getenv("MONGODB_DATABASE")
    or "quantum_vault"
)


# ==========================================
# VALIDATE CONFIGURATION
# ==========================================

if not MONGODB_URI:
    raise RuntimeError(
        "MONGODB_URI is missing from backend/.env"
    )

if not DATABASE_NAME.strip():
    raise RuntimeError(
        "Database name cannot be empty"
    )


# ==========================================
# MONGODB CLIENT
# ==========================================

client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=10000,
    connectTimeoutMS=10000,
    socketTimeoutMS=20000,
    retryWrites=True,
)


database = client[DATABASE_NAME]


# ==========================================
# DATABASE FUNCTIONS
# ==========================================

def get_database():
    """Return the configured MongoDB database."""
    return database


def get_collection(collection_name: str = "documents"):
    """
    Return a MongoDB collection.

    Default collection:
        documents

    Migration test collection:
        migration_test_documents
    """

    if (
        not isinstance(collection_name, str)
        or not collection_name.strip()
    ):
        raise ValueError("Invalid collection name")

    return database[collection_name.strip()]


def check_database_connection():
    """
    Verify MongoDB connectivity using ping.

    Returns:
        True if MongoDB is reachable.

    Raises:
        MongoDB connection exceptions if unreachable.
    """

    client.admin.command("ping")
    return True


def close_database_connection():
    """Close the MongoDB client connection."""
    client.close()
