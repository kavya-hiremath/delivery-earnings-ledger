"""Environment-based configuration for MySQL + Flask."""

import os
from datetime import timedelta
from urllib.parse import quote_plus


def _build_mysql_uri(prefix: str = "DB") -> str:
    """Build a safe SQLAlchemy PyMySQL URI from discrete environment variables."""
    host = os.getenv(f"{prefix}_HOST", "127.0.0.1").strip()
    port = os.getenv(f"{prefix}_PORT", "3306").strip()
    name = os.getenv(f"{prefix}_NAME", "delivery_ledger_db").strip()
    user = os.getenv(f"{prefix}_USER", "root").strip()
    password = os.getenv(f"{prefix}_PASSWORD", "")
    encoded_user = quote_plus(user)
    encoded_pass = quote_plus(password)
    return (
        f"mysql+pymysql://{encoded_user}:{encoded_pass}@{host}:{port}/{name}"
        "?charset=utf8mb4"
    )


class Config:
    """Base configuration shared across environments."""

    SECRET_KEY = os.getenv("FLASK_SECRET_KEY") or os.urandom(32).hex()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "pool_size": 5,
        "max_overflow": 10,
    }

    # Secure session defaults
    PERMANENT_SESSION_LIFETIME = timedelta(
        minutes=int(os.getenv("SESSION_TIMEOUT_MINUTES", "60"))
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    WTF_CSRF_TIME_LIMIT = 3600

    # Business metadata (displayed on receipts and reports)
    BUSINESS_NAME = os.getenv("BUSINESS_NAME", "Delivery Earnings and Payment Ledger")
    BUSINESS_ADDRESS = os.getenv("BUSINESS_ADDRESS", "Small Business Delivery Operations")
    BUSINESS_PHONE = os.getenv("BUSINESS_PHONE", "")
    DEFAULT_DELIVERY_RATE = os.getenv("DEFAULT_DELIVERY_RATE", "30.00")

    # Pagination
    ITEMS_PER_PAGE = 20

    # Brute-force protection (per session/IP window in memory for simple single-process deployments)
    MAX_LOGIN_ATTEMPTS = 5
    LOGIN_LOCKOUT_SECONDS = 300


class DevelopmentConfig(Config):
    """Local Windows/macOS/Linux development configuration."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri("DB")


class ProductionConfig(Config):
    """Production configuration requiring explicit environment secrets."""

    DEBUG = False
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri("DB")
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"


class TestingConfig(Config):
    """Automated pytest configuration targeting a dedicated MySQL test database."""

    TESTING = True
    WTF_CSRF_ENABLED = True
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri("TEST_DB")
    SESSION_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=15)


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
