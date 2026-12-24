"""Application configuration for RuleWise AI."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Base configuration using environment variables with safe local defaults."""

    APP_NAME = "RuleWise AI"
    APP_TAGLINE = "Smart Conversations. Clear Responses. No Guesswork."

    SECRET_KEY = os.environ.get("RULEWISE_SECRET_KEY", "rulewise-ai-dev-secret-change-in-prod")
    DATABASE_PATH = os.environ.get(
        "RULEWISE_DB_PATH", str(BASE_DIR / "database" / "rulewise.db")
    )
    RULES_DIR = os.environ.get("RULEWISE_RULES_DIR", str(BASE_DIR / "rules"))

    # Default admin account seeded into SQLite on first run (password hashed via Werkzeug).
    DEFAULT_ADMIN_USERNAME = os.environ.get("RULEWISE_ADMIN_USER", "admin")
    DEFAULT_ADMIN_PASSWORD = os.environ.get("RULEWISE_ADMIN_PASS", "admin123")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    JSON_SORT_KEYS = False


class TestConfig(Config):
    """Configuration overrides for automated tests."""

    TESTING = True
    SECRET_KEY = "rulewise-test-secret"
