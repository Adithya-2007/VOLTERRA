"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import List, Optional

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_DEFAULT_SECRET = "volterra-dev-only-secret-change-in-production-32chars"


def normalize_database_url(url: str) -> str:
    """Normalize managed PostgreSQL URLs (Render/Neon/Heroku) to psycopg v3 driver."""
    trimmed = url.strip()
    if trimmed.startswith("postgres://"):
        return "postgresql+psycopg://" + trimmed[len("postgres://") :]
    if trimmed.startswith("postgresql://"):
        return "postgresql+psycopg://" + trimmed[len("postgresql://") :]
    return trimmed


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "VOLTERRA"
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = _DEV_DEFAULT_SECRET
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    DATABASE_URL: str = "sqlite:///./volterra.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    # Intelligence & Safety defaults
    DEFAULT_RESERVE_PCT: float = 20.0
    MIN_BATTERY_SOH_PCT: float = 70.0
    MIN_BATTERY_TEMP_C: float = 5.0
    MAX_BATTERY_TEMP_C: float = 45.0
    MAX_TELEMETRY_AGE_SECONDS: int = 1800
    OPTIMIZER_TIME_LIMIT_SECONDS: float = 5.0

    # Rate limiting (requests per minute for auth routes)
    AUTH_RATE_LIMIT_PER_MIN: int = 60

    # Explicit seed & demo account controls (never hardcoded in production)
    SEED_DEMO_DATA: bool = False
    ENABLE_DEMO_ACCOUNTS: bool = False
    ADMIN_SEED_EMAIL: Optional[str] = None
    ADMIN_SEED_PASSWORD: Optional[str] = None
    DEMO_JUDGE_EMAIL: str = "judge@volterra.ai"
    DEMO_JUDGE_PASSWORD: Optional[str] = None
    DEMO_DRIVER_EMAIL: str = "driver@volterra.ai"
    DEMO_DRIVER_PASSWORD: Optional[str] = None

    @property
    def normalized_database_url(self) -> str:
        return normalize_database_url(self.DATABASE_URL)

    @property
    def is_postgres(self) -> bool:
        return self.normalized_database_url.startswith("postgresql")

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @field_validator("SECRET_KEY")
    @classmethod
    def check_secret_length(cls, v: str) -> str:
        if len(v) < 16:
            raise ValueError("SECRET_KEY must be at least 16 characters")
        return v

    @model_validator(mode="after")
    def validate_production_guardrails(self) -> "Settings":
        if self.is_production:
            if self.SECRET_KEY == _DEV_DEFAULT_SECRET or len(self.SECRET_KEY) < 32:
                raise ValueError(
                    "In production (APP_ENV=production), SECRET_KEY must be a unique secret >= 32 chars."
                )
            if self.normalized_database_url.startswith("sqlite"):
                raise ValueError(
                    "SQLite is disallowed when APP_ENV=production. Provide a PostgreSQL DATABASE_URL."
                )
            if "*" in self.cors_origins_list:
                raise ValueError(
                    "Wildcard '*' in CORS_ORIGINS is disallowed in production. Specify explicit origins."
                )
            if self.ENABLE_DEMO_ACCOUNTS and (not self.DEMO_JUDGE_PASSWORD or len(self.DEMO_JUDGE_PASSWORD) < 12):
                raise ValueError(
                    "ENABLE_DEMO_ACCOUNTS=true in production requires DEMO_JUDGE_PASSWORD (>= 12 chars)."
                )
            if self.ADMIN_SEED_PASSWORD and len(self.ADMIN_SEED_PASSWORD) < 12:
                raise ValueError(
                    "ADMIN_SEED_PASSWORD must be at least 12 characters in production."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
