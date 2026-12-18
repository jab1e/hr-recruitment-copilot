"""Application configuration loaded from environment variables and .env files."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the HR Recruitment Copilot backend (SPEC §2.1)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    DATABASE_URL: str = "sqlite:///./data/hr_copilot.db"
    STORAGE_DIR: str = "./data/cv_files"
    APP_SECRET_KEY: str = "dev-secret-change-in-production-min-32-chars!"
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
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


def validate_production_security(settings_obj: "Settings | None" = None) -> None:
    """Fail fast when production is running with an unsafe secret key."""
    cfg = settings_obj or settings
    default_key = "dev-secret-change-in-production-min-32-chars!"
    if cfg.APP_ENV.lower() == "production":
        if cfg.APP_SECRET_KEY == default_key or len(cfg.APP_SECRET_KEY) < 32:
            raise RuntimeError(
                "APP_SECRET_KEY tidak aman untuk produksi. "
                "Set APP_SECRET_KEY acak minimal 32 karakter saat APP_ENV=production."
            )


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings singleton."""
    return Settings()


settings = get_settings()
