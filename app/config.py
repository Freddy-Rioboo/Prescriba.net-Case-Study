"""Environment-specific configuration classes for Prescriba Case Study.

Highlights:
  - Strict separation between `DevelopmentConfig`, `TestingConfig`,
    `DemoSandboxConfig` (ephemeral SQLite WAL), and `ProductionConfig`.
  - `ProductionConfig` refuses to boot without an explicit `DATABASE_URL`
    (eliminating silent fallback to local SQLite [Audit 6 / ALTA-07]).
  - Hardened session lifetimes ([SEC-06]) and CSRF token expiration ([SEC-13]).
"""
from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"


def _normalize_db_url(raw_url: str | None) -> str | None:
    if not raw_url:
        return None
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql://", 1)
    return raw_url


def _default_sqlite_uri(filename: str = "demo_sandbox.db") -> str:
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(INSTANCE_DIR / filename).as_posix()}"


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "demo-sandbox-public-key-prescriba-case-study")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Session & CSRF hardening ([SEC-06], [SEC-13])
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = timedelta(
        seconds=int(os.getenv("SESSION_LIFETIME_SECONDS", str(60 * 60 * 12)))
    )
    SESSION_IDLE_TIMEOUT_SECONDS = int(os.getenv("SESSION_IDLE_TIMEOUT_SECONDS", "1800"))
    WTF_CSRF_TIME_LIMIT = int(os.getenv("WTF_CSRF_TIME_LIMIT", "3600"))

    # Upload & PDF safety limits
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH_MB", "5")) * 1024 * 1024

    # Sandbox flags
    SANDBOX_MODE = True
    DEMO_AUTO_RESET_HOURS = int(os.getenv("DEMO_AUTO_RESET_HOURS", "4"))
    USE_PROXY_FIX = False
    ENABLE_TALISMAN = False

    # CSP compatible with official Prescriba UI CDNs (Bootstrap 5, Google Fonts, Chart.js)
    CSP_POLICY = {
        "default-src": ["'self'"],
        "script-src": ["'self'", "'unsafe-inline'", "https://cdn.jsdelivr.net"],
        "style-src": [
            "'self'",
            "'unsafe-inline'",
            "https://cdn.jsdelivr.net",
            "https://fonts.googleapis.com",
        ],
        "font-src": [
            "'self'",
            "https://fonts.gstatic.com",
            "https://cdn.jsdelivr.net",
            "data:",
        ],
        "img-src": ["'self'", "data:", "blob:"],
        "connect-src": ["'self'"],
        "frame-ancestors": ["'self'"],
    }


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = _normalize_db_url(os.getenv("DATABASE_URL")) or _default_sqlite_uri("dev_sandbox.db")
    ENABLE_TALISMAN = False


class DemoSandboxConfig(BaseConfig):
    """Hosted live demo config (`demo.prescriba.net`) and zero-config local runner."""

    DEBUG = os.getenv("DEBUG", "0").strip().lower() in {"1", "true", "yes"}
    SQLALCHEMY_DATABASE_URI = _normalize_db_url(os.getenv("DATABASE_URL")) or _default_sqlite_uri("demo_sandbox.db")
    SANDBOX_MODE = True
    USE_PROXY_FIX = True
    ENABLE_TALISMAN = os.getenv("DISABLE_TALISMAN", "0").strip().lower() not in {"1", "true", "yes", "on"}
    SESSION_COOKIE_SECURE = ENABLE_TALISMAN


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    DEMO_AUTO_RESET_HOURS = 0
    ENABLE_TALISMAN = False
    USE_PROXY_FIX = False


class ProductionConfig(BaseConfig):
    """Reference production configuration requiring explicit external PostgreSQL."""

    DEBUG = False
    SANDBOX_MODE = False
    USE_PROXY_FIX = True
    ENABLE_TALISMAN = True
    SESSION_COOKIE_SECURE = True

    @classmethod
    def resolve_database_uri(cls) -> str:
        url = _normalize_db_url(os.getenv("DATABASE_URL"))
        if not url:
            raise RuntimeError(
                "DATABASE_URL is mandatory in ProductionConfig; silent SQLite fallback is disabled."
            )
        return url


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "demo_sandbox": DemoSandboxConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
