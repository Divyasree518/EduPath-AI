"""Environment-backed configuration classes for EduPath AI."""

import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"


def load_env() -> bool:
    """Load environment variables from the project root .env file using an absolute path."""
    if ENV_PATH.is_file():
        return load_dotenv(dotenv_path=ENV_PATH, override=False)
    return False


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


DEFAULT_DEV_CORS_ORIGINS = [
    "http://127.0.0.1:5500",
    "http://localhost:5500",
    "http://127.0.0.1:5000",
    "http://localhost:5000",
]


def _parse_cors_origins(value: str | None, strict: bool = False) -> list[str]:
    raw = (value or "").strip()
    if not raw or raw == "*":
        if strict:
            return []
        return list(DEFAULT_DEV_CORS_ORIGINS)

    origins = [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]
    if strict and "*" in origins:
        return ["*"]
    return [o for o in origins if o != "*"] if not strict else origins


# Ensure root .env is loaded before class attributes are evaluated
load_env()


class BaseConfig:
    """Shared base configuration loaded from environment variables."""

    APP_NAME = "EduPath AI Backend"
    API_VERSION = "1.0.0"
    ENV_FILE_PATH = str(ENV_PATH)

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-fallback-change-in-env")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
    JWT_EXPIRATION_MINUTES = int(os.getenv("JWT_EXPIRATION_MINUTES", "1440"))
    JWT_ALGORITHM = "HS256"
    DEBUG = _parse_bool(os.getenv("FLASK_DEBUG"), default=False)
    TESTING = False

    HOST = os.getenv("FLASK_HOST", "127.0.0.1")
    PORT = int(os.getenv("FLASK_PORT", "5000"))

    CORS_ORIGINS = _parse_cors_origins(os.getenv("CORS_ORIGINS"), strict=False)

    # External credentials (never hardcoded, never silently fall back to root)
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
    GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()

    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "")

    JSON_SORT_KEYS = False
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024  # 6 MB hard request ceiling
    RATELIMIT_ENABLED = True
    RATELIMIT_ENABLED_IN_TESTING = False
    LOG_LEVEL = (os.getenv("LOG_LEVEL") or "INFO").strip().upper()
    UPLOAD_DIR = (os.getenv("UPLOAD_DIR") or str(PROJECT_ROOT / "uploads" / "resumes")).strip()
    WAITRESS_HOST = (os.getenv("WAITRESS_HOST") or "127.0.0.1").strip()
    WAITRESS_PORT = int(os.getenv("PORT") or os.getenv("WAITRESS_PORT") or "8000")
    WAITRESS_THREADS = int(os.getenv("WAITRESS_THREADS", "8"))
    TRUSTED_PROXY_COUNT = int(os.getenv("TRUSTED_PROXY_COUNT", "0"))


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG = _parse_bool(os.getenv("FLASK_DEBUG"), default=True)


class ProductionConfig(BaseConfig):
    """Production configuration."""

    DEBUG = False
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


class TestingConfig(BaseConfig):
    """Automated test configuration."""

    TESTING = True
    DEBUG = False
    RATELIMIT_ENABLED = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config(config_name: str | None = None):
    """Ensure root .env is loaded and return a freshly synced configuration class."""
    load_env()
    env_name = (config_name or os.getenv("FLASK_ENV", "development")).strip().lower()
    base_cls = CONFIG_MAP.get(env_name, DevelopmentConfig)

    class DynamicConfig(base_cls):
        SECRET_KEY = os.getenv("SECRET_KEY", base_cls.SECRET_KEY)
        JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
        JWT_EXPIRATION_MINUTES = int(os.getenv("JWT_EXPIRATION_MINUTES", "1440"))
        JWT_ALGORITHM = "HS256"
        HOST = os.getenv("FLASK_HOST", base_cls.HOST)
        PORT = int(os.getenv("FLASK_PORT", str(base_cls.PORT)))
        CORS_ORIGINS = _parse_cors_origins(os.getenv("CORS_ORIGINS"), strict=(env_name == "production"))
        GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
        DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
        GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
        MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
        MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
        MYSQL_USER = os.getenv("MYSQL_USER", "")
        MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
        MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "")
        LOG_LEVEL = (os.getenv("LOG_LEVEL") or "INFO").strip().upper()
        UPLOAD_DIR = (os.getenv("UPLOAD_DIR") or str(PROJECT_ROOT / "uploads" / "resumes")).strip()
        default_waitress_host = "0.0.0.0" if (env_name == "production" or os.getenv("PORT")) else "127.0.0.1"
        WAITRESS_HOST = (os.getenv("WAITRESS_HOST") or default_waitress_host).strip()
        WAITRESS_PORT = int(os.getenv("PORT") or os.getenv("WAITRESS_PORT") or "8000")
        WAITRESS_THREADS = int(os.getenv("WAITRESS_THREADS", "8"))
        TRUSTED_PROXY_COUNT = int(os.getenv("TRUSTED_PROXY_COUNT", "0"))

    if env_name == "development":
        DynamicConfig.DEBUG = _parse_bool(os.getenv("FLASK_DEBUG"), default=True)
    elif env_name == "production":
        DynamicConfig.DEBUG = False
        DynamicConfig.TESTING = False
        DynamicConfig.RATELIMIT_ENABLED = True
        secret = (DynamicConfig.SECRET_KEY or "").strip()
        jwt_secret = (DynamicConfig.JWT_SECRET_KEY or "").strip()
        if (
            not secret
            or secret == "dev-insecure-fallback-change-in-env"
            or secret.startswith("replace-with")
            or len(secret) < 24
        ):
            raise ValueError("Production requires a strong non-default SECRET_KEY (>= 24 chars).")
        if not jwt_secret or jwt_secret.startswith("replace-with") or len(jwt_secret) < 32:
            raise ValueError("Production requires a strong JWT_SECRET_KEY (>= 32 chars).")
        origins = DynamicConfig.CORS_ORIGINS
        if not origins or "*" in origins or not all(o.startswith(("http://", "https://")) for o in origins):
            raise ValueError(
                "Production requires explicit CORS_ORIGINS URLs (e.g. https://app.example.com); wildcard '*' is disabled."
            )
    elif env_name == "testing":
        DynamicConfig.TESTING = True
        DynamicConfig.DEBUG = False
        DynamicConfig.RATELIMIT_ENABLED = False

    return DynamicConfig
