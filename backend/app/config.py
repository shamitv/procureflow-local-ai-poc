"""Application configuration via environment variables (pydantic-settings)."""
import re
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # repo root

PLACEHOLDER_JWT_SECRETS = {
    "change-me-in-production-use-a-long-random-string",
    "change-me",
    "secret",
    "changeme",
}
MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), env_file_encoding="utf-8", extra="ignore")

    # Ports / URLs
    backend_port: int = 8100
    mock_supplier_port: int = 8102
    frontend_port: int = 5173
    supplier_base_url: str = "http://127.0.0.1:8102"

    # Database
    database_path: str = "data/procureflow.db"

    # Auth — no default: must be set explicitly via environment or .env
    jwt_secret: str = ""
    jwt_expire_hours: int = 12

    # Business rules
    tax_rate_default: float = 0.18           # GST rate applied to subtotal (server-side only)
    approval_threshold_paise: int = 10_000_000  # ₹1,00,000 in paise

    log_level: str = "INFO"

    # Security hardening
    enable_test_hooks: bool = False          # allow simulate= failure hooks through the API (dev only)
    trust_x_forwarded_for: bool = False      # honor X-Forwarded-For for audit logging (only behind a trusted proxy)
    cookie_secure: bool = False              # set Secure flag on auth cookies (enable over HTTPS)
    login_rate_limit_per_minute: int = 10    # per-IP fixed window on /auth/login
    max_request_bytes: int = 1_000_000       # reject larger request bodies with 413

    def resolved_database_path(self) -> Path:
        p = Path(self.database_path)
        if not p.is_absolute():
            p = BASE_DIR / p
        return p

    def validate_jwt_secret(self) -> None:
        """Raise RuntimeError if the JWT secret is unset, a known placeholder or too short."""
        secret = self.jwt_secret.strip()
        if not secret:
            raise RuntimeError(
                "JWT_SECRET is not set. Generate one with `openssl rand -hex 32` and put it in .env "
                "before starting the backend (see scripts/setup.sh)."
            )
        if secret.lower() in PLACEHOLDER_JWT_SECRETS or re.fullmatch(r"change-me[\w-]*", secret.lower()):
            raise RuntimeError(
                "JWT_SECRET is set to a known placeholder value. Refusing to start — generate a real random secret "
                "with `openssl rand -hex 32` and update .env."
            )
        if len(secret) < MIN_JWT_SECRET_LENGTH:
            raise RuntimeError(f"JWT_SECRET is too short ({len(secret)} chars); use at least {MIN_JWT_SECRET_LENGTH} characters.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
