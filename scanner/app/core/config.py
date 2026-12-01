import json
from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings and environment configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # General App Settings
    APP_NAME: str = "DPDP Ready Scanner"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "insecure-secret-key-for-development-only-change-in-prod"
    SCANNER_API_KEY: str | None = None
    DATA_ENCRYPTION_KEY: str | None = None

    # Server Settings
    SCANNER_HOST: str = "0.0.0.0"
    SCANNER_PORT: int = 8000
    SCANNER_API_PREFIX: str = "/api/v1"
    MAX_REQUEST_BODY_BYTES: int = 15 * 1024 * 1024  # 15 MB
    MAX_JSON_BODY_BYTES: int = 1 * 1024 * 1024  # 1 MB

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    SCAN_RATE_LIMIT_PER_MINUTE: int = 30

    # Data Retention Rules
    SCAN_ARTIFACT_RETENTION_DAYS: int = 30
    AI_LOG_RETENTION_DAYS: int = 90
    DELETE_ARTIFACTS_AFTER_SCAN: bool = False

    # Logging & Error Tracking
    LOG_FORMAT: Literal["auto", "text", "json"] = "auto"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    SENTRY_DSN: str | None = None
    SENTRY_ENVIRONMENT: str | None = None
    SENTRY_RELEASE: str | None = None
    SENTRY_TRACES_SAMPLE_RATE: float = 0.0

    # Database Connection Pooling
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800

    # CORS Settings
    CORS_ORIGINS: list[str] | str = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @classmethod
    def _parse_cors(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return [str(i).strip() for i in parsed if str(i).strip()]
            except Exception:
                return [i.strip() for i in v.split(",") if i.strip()]
        return [str(i).strip() for i in v if str(i).strip()]

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        self.CORS_ORIGINS = self._parse_cors(self.CORS_ORIGINS)
        if "*" in self.CORS_ORIGINS:
            raise ValueError("CORS_ORIGINS must not contain wildcard '*' when credentials are enabled.")
        if self.ENVIRONMENT == "production":
            if (
                not self.SECRET_KEY
                or "insecure" in self.SECRET_KEY.lower()
                or "change" in self.SECRET_KEY.lower()
                or len(self.SECRET_KEY) < 32
            ):
                raise ValueError(
                    "SECRET_KEY must be a strong secret of at least 32 characters in production."
                )
            if not self.SCANNER_API_KEY or len(self.SCANNER_API_KEY) < 24:
                raise ValueError(
                    "SCANNER_API_KEY must be configured (min 24 chars) in production."
                )
            if not self.DATA_ENCRYPTION_KEY or len(self.DATA_ENCRYPTION_KEY) < 24:
                raise ValueError(
                    "DATA_ENCRYPTION_KEY must be configured (min 24 chars) in production."
                )
            if not self.REDIS_URL:
                raise ValueError("REDIS_URL must be configured in production.")
            if self.STORAGE_BACKEND == "s3" and not self.AWS_S3_BUCKET_NAME:
                raise ValueError(
                    "AWS_S3_BUCKET_NAME must be configured when STORAGE_BACKEND='s3' in production."
                )
        if not 0.0 <= self.SENTRY_TRACES_SAMPLE_RATE <= 1.0:
            raise ValueError("SENTRY_TRACES_SAMPLE_RATE must be between 0.0 and 1.0.")
        if self.DB_POOL_SIZE < 1 or self.DB_MAX_OVERFLOW < 0:
            raise ValueError("Database pool settings must have positive pool size and non-negative overflow.")
        return self

    @property
    def effective_log_format(self) -> Literal["text", "json"]:
        """Resolve JSON logging automatically for production and staging."""
        if self.LOG_FORMAT == "auto":
            return "json" if self.ENVIRONMENT in ("production", "staging") else "text"
        return self.LOG_FORMAT

    @property
    def effective_scanner_api_key(self) -> str:
        """Internal service-to-service API key shared between Web and Scanner."""
        return self.SCANNER_API_KEY or self.SECRET_KEY

    @property
    def effective_encryption_secret(self) -> str:
        """Secret used to derive AES-256-GCM encryption keys at rest."""
        return self.DATA_ENCRYPTION_KEY or self.SECRET_KEY

    # Database Configuration
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "dpdp_ready"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str | None = None
    SYNC_DATABASE_URL: str | None = None

    @property
    def async_database_url(self) -> str:
        if self.DATABASE_URL:
            # Normalize to asyncpg driver if postgresql://
            if self.DATABASE_URL.startswith("postgresql://"):
                return self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
            return self.DATABASE_URL
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    @property
    def sync_database_url(self) -> str:
        if self.SYNC_DATABASE_URL:
            return self.SYNC_DATABASE_URL
        if self.DATABASE_URL:
            # Normalize to psycopg2 driver
            url = self.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
            if url.startswith("postgresql://"):
                url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
            return url
        return f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    # Redis and Celery
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # Storage Abstraction Settings
    STORAGE_BACKEND: Literal["local", "s3"] = "local"
    LOCAL_STORAGE_PATH: str = "./data/storage"

    # AWS S3 Settings (for S3 storage backend)
    AWS_ACCESS_KEY_ID: str | None = None
    AWS_SECRET_ACCESS_KEY: str | None = None
    AWS_REGION: str = "ap-south-1"
    AWS_S3_BUCKET_NAME: str | None = None
    AWS_S3_ENDPOINT_URL: str | None = None

    # Controlled AI Assistant (OpenAI-compatible provider config)
    AI_ENABLED: bool = True
    AI_API_BASE_URL: str = "https://api.openai.com/v1"
    AI_API_KEY: str | None = None
    AI_MODEL: str = "gpt-4o-mini"
    AI_TIMEOUT_SECONDS: float = 20.0
    AI_MAX_RETRIES: int = 2
    AI_MAX_INPUT_TOKENS: int = 2000
    AI_MAX_OUTPUT_TOKENS: int = 700
    AI_TEMPERATURE: float = 0.2
    AI_DAILY_COST_LIMIT_USD: float = 5.0
    AI_DAILY_REQUEST_LIMIT: int = 100
    AI_INPUT_COST_PER_1K_USD: float = 0.00015
    AI_OUTPUT_COST_PER_1K_USD: float = 0.0006


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()


settings = get_settings()
