
import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

# Load environment variables from backend/.env
BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

MONGODB_URI = os.getenv("MONGODB_URI")
DATABASE_NAME = os.getenv("MONGODB_DATABASE", "quantum_vault")

if not MONGODB_URI:
    raise RuntimeError("MONGODB_URI is missing from backend/.env")

client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=10000
)

database = client[DATABASE_NAME]


def get_database():
    """Return the MongoDB database instance."""
    return database


def get_collection(collection_name: str = "documents"):
    """
    Return a MongoDB collection.

    Default collection: documents
    Test collection: migration_test_documents
    """
    if (
        not isinstance(collection_name, str)
        or not collection_name.strip()
    ):
        raise ValueError("Invalid collection name")

    return get_database()[collection_name]


def check_database_connection():
    """Check whether MongoDB is reachable."""
    client.admin.command("ping")
    return True
