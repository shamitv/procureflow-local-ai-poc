"""Application configuration via environment variables (pydantic-settings)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # repo root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), env_file_encoding="utf-8", extra="ignore")

    # Ports / URLs
    backend_port: int = 8100
    mock_supplier_port: int = 8102
    frontend_port: int = 5173
    supplier_base_url: str = "http://127.0.0.1:8102"

    # Database
    database_path: str = "data/procureflow.db"

    # Auth
    jwt_secret: str = "change-me-in-production-use-a-long-random-string"
    jwt_expire_hours: int = 12

    # Business rules
    tax_rate_default: float = 0.18           # GST rate applied to subtotal
    approval_threshold_paise: int = 10_000_000  # ₹1,00,000 in paise

    log_level: str = "INFO"

    def resolved_database_path(self) -> Path:
        p = Path(self.database_path)
        if not p.is_absolute():
            p = BASE_DIR / p
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
