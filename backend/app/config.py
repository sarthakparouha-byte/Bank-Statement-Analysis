"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
ROOT_DIR = BASE_DIR.parent  # workspace root

load_dotenv(ROOT_DIR / ".env")
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration supporting SQLite now and PostgreSQL in production."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-secret-change-in-prod")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY + "-jwt")
    JWT_EXPIRY_HOURS = int(os.getenv("JWT_EXPIRY_HOURS", "12"))

    INSTANCE_DIR = BASE_DIR / "instance"
    UPLOAD_FOLDER = str(Path(os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "uploads"))).resolve())
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    Path(UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)

    _default_db = f"sqlite:///{(INSTANCE_DIR / 'bsa.db').as_posix()}"
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", _default_db)
    # Normalize relative sqlite:///bsa.db into instance dir when used directly
    if SQLALCHEMY_DATABASE_URI == "sqlite:///bsa.db":
        SQLALCHEMY_DATABASE_URI = _default_db
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    ALLOWED_EXTENSIONS = {"pdf", "csv", "xlsx", "xls"}
    RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "90"))

    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        ).split(",")
        if o.strip()
    ]

    # OCR Configuration
    TESSERACT_CMD = os.getenv("TESSERACT_CMD", "")
    OCR_DPI = int(os.getenv("OCR_DPI", "250"))

    # Ollama LLM Configuration (never hardcode model name outside config)
    OLLAMA_ENABLED = os.getenv("OLLAMA_ENABLED", "true").lower() in ("1", "true", "yes")
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
    OLLAMA_TIMEOUT_SECONDS = int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "60"))

    # Default seeded users for local setup/demo (disable or override in production)
    SEED_DEFAULT_USERS = os.getenv("SEED_DEFAULT_USERS", "true").lower() in ("1", "true", "yes")
    DEFAULT_ADMIN_USERNAME = os.getenv("DEFAULT_ADMIN_USERNAME", "admin")
    DEFAULT_ADMIN_PASSWORD = os.getenv("DEFAULT_ADMIN_PASSWORD", "Aavas@Admin2026")
    DEFAULT_ANALYST_USERNAME = os.getenv("DEFAULT_ANALYST_USERNAME", "analyst")
    DEFAULT_ANALYST_PASSWORD = os.getenv("DEFAULT_ANALYST_PASSWORD", "Aavas@Analyst2026")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    OLLAMA_ENABLED = False
    SEED_DEFAULT_USERS = True
    JWT_SECRET_KEY = "test-jwt-secret-key-for-unit-tests-only"
