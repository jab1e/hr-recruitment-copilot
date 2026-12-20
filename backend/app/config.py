"""Application configuration loaded from environment variables and .env files."""

from functools import lru_cache
import json
from typing import Annotated

from cryptography.fernet import Fernet
from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the HR Recruitment Copilot backend (SPEC §2.1)."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    DATABASE_URL: str = "sqlite:///./data/hr_copilot.db"
    STORAGE_DIR: str = "./data/cv_files"
    APP_SECRET_KEY: str = "dev-secret-change-in-production-min-32-chars!"
    PII_ENCRYPTION_KEY: str = ""
    AI_PROVIDER: str = "mock"  # "mock" | "gemini" | "openai_compatible"
    AI_BASE_URL: str = ""
    AI_API_KEY: str = ""
    AI_MODEL: str = "gemini-2.5-flash"
    MAX_CONCURRENCY_CLOUD: int = 3
    MAX_CONCURRENCY_LOCAL: int = 1
    DEFAULT_RETENTION_DAYS: int = 90

    # Non-SPEC runtime conveniences.
    APP_NAME: str = "HR Recruitment Copilot"
    API_PREFIX: str = "/api"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24
    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                return json.loads(stripped)
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return value


def validate_production_security(settings_obj: "Settings | None" = None) -> None:
    """Fail fast when non-dev environments run with an unsafe secret key."""
    cfg = settings_obj or settings
    default_key = "dev-secret-change-in-production-min-32-chars!"
    env = cfg.APP_ENV.strip().lower()
    secret = cfg.APP_SECRET_KEY.strip()
    if env not in {"development", "dev", "test", "testing"}:
        if (
            not secret
            or secret == default_key
            or len(secret) < 32
            or secret.lower().startswith(("dev-secret-", "change-me-"))
        ):
            raise RuntimeError(
                "APP_SECRET_KEY tidak aman untuk produksi. "
                "Set APP_SECRET_KEY acak minimal 32 karakter saat APP_ENV bukan development/test."
            )
    pii_key = cfg.PII_ENCRYPTION_KEY.strip()
    if pii_key:
        try:
            Fernet(pii_key.encode("ascii"))
        except (ValueError, TypeError) as exc:
            raise RuntimeError(
                "PII_ENCRYPTION_KEY tidak valid. Gunakan Fernet key yang valid."
            ) from exc


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings singleton."""
    return Settings()


settings = get_settings()
