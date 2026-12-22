
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Application settings
    app_name: str = "Enterprise RAG Platform"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = False

    # Database - restricted application account
    database_url: str

    # Database - privileged account for Alembic migrations
    migration_database_url: str | None = None

    # Groq LLM
    groq_api_key: str
    groq_model: str = "openai/gpt-oss-20b"

    # JWT Authentication
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Redis URL
    redis_url: str = "redis://localhost:6379/0"

settings = Settings()
