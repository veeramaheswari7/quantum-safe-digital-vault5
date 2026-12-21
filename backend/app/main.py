
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError

from app.database.connection import database, check_database_connection
from app.api.auth import router as auth_router
from app.api.documents import router as documents_router
from app.api.users import router as users_router

app = FastAPI(
    title="Quantum-Safe Digital Vault API",
    description="Backend API for secure digital document storage",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routes
app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(users_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to Quantum-Safe Digital Vault API",
        "status": "running"
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Quantum-Safe Digital Vault",
        "backend": "FastAPI",
        "version": "1.0.0"
    }


@app.get("/api/database-health")
def database_health():
    try:
        check_database_connection()
        return {
            "status": "connected",
            "database": database.name,
            "message": "MongoDB Atlas connection successful"
        }
    except PyMongoError:
        return {
            "status": "disconnected",
            "message": "Could not connect to MongoDB Atlas"
        }
