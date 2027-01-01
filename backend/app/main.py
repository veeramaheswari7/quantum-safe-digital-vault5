
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError

from app.api.activity_logs import router as activity_logs_router

# Existing API routers
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.documents import router as documents_router
from app.api.key_management import router as key_management_router

# New API routers
from app.api.security_center import router as security_center_router
from app.api.users import router as users_router
from app.database.connection import check_database_connection, database

# --------------------------------------------------
# INITIALIZE FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Quantum-Safe Digital Vault API",
    description=(
        "Backend API for secure digital document storage "
        "using Post-Quantum Cryptography"
    ),
    version="1.0.0"
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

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


# --------------------------------------------------
# REGISTER API ROUTERS
# --------------------------------------------------

# Authentication
app.include_router(auth_router)

# Document management
app.include_router(documents_router)

# User management
app.include_router(users_router)

# Dashboard
app.include_router(dashboard_router)

# Security Center
app.include_router(security_center_router)

# Key Management
app.include_router(key_management_router)

# Activity Logs
app.include_router(activity_logs_router)


# --------------------------------------------------
# HOME ENDPOINT
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to Quantum-Safe Digital Vault API",
        "status": "running",
        "version": "1.0.0"
    }


# --------------------------------------------------
# BACKEND HEALTH CHECK
# --------------------------------------------------

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Quantum-Safe Digital Vault",
        "backend": "FastAPI",
        "version": "1.0.0"
    }


# --------------------------------------------------
# MONGODB CONNECTION HEALTH CHECK
# --------------------------------------------------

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
