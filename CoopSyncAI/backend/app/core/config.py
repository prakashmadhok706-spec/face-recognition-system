"""Centralized environment and storage path configuration for CoopSync AI."""

import logging
import os

APP_ENV: str = os.getenv("APP_ENV", "development").strip().lower()
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").strip().upper()

_ALLOWED_ORIGINS_RAW = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000",
)
ALLOWED_ORIGINS: list[str] = [o.strip() for o in _ALLOWED_ORIGINS_RAW.split(",") if o.strip()]

_WEAK_JWT_SECRETS = {
    "",
    "coopsync_enterprise_jwt_sih2026_super_secure_key_1029384756",
    "change_this_jwt_secret_in_production",
    "replace_with_a_64_char_random_hex_secret",
}

logger = logging.getLogger("coopsync.api")


def get_workspace_root() -> str:
    env_root = os.getenv("STORAGE_ROOT")
    if env_root:
        os.makedirs(env_root, exist_ok=True)
        return os.path.abspath(env_root)
    return os.path.normpath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..")
    )


def get_data_dir() -> str:
    env_data = os.getenv("DATA_DIR")
    if env_data:
        os.makedirs(env_data, exist_ok=True)
        return os.path.abspath(env_data)
    d = os.path.join(get_workspace_root(), "data")
    os.makedirs(d, exist_ok=True)
    return d


def validate_runtime_config() -> None:
    """Validate critical security & environment configuration at startup."""
    jwt_secret = os.getenv("JWT_SECRET_KEY", "")
    if APP_ENV == "production":
        if jwt_secret in _WEAK_JWT_SECRETS or len(jwt_secret) < 32:
            raise RuntimeError(
                "FATAL: JWT_SECRET_KEY must be set to a strong secret (>= 32 chars) in production."
            )
        if "*" in ALLOWED_ORIGINS:
            raise RuntimeError(
                "FATAL: Wildcard '*' is forbidden in ALLOWED_ORIGINS when credentials are enabled."
            )
    elif jwt_secret in _WEAK_JWT_SECRETS:
        logger.warning("Using development fallback JWT_SECRET_KEY (APP_ENV=%s).", APP_ENV)
