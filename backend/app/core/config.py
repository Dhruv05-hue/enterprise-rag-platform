
from pathlib import Path
from typing import Literal

from pydantic import (
    Field,
    RedisDsn,
    TypeAdapter,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application settings
    app_name: str = "Enterprise RAG Platform"
    app_version: str = "1.0.0"
    environment: Literal["development", "testing", "production"] = "development"
    debug: bool = False
        # Frontend security origins
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    trusted_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    # Database - restricted application account
    database_url: str

    # Database - privileged account for Alembic migrations
    migration_database_url: str | None = None

    # Groq LLM
    groq_api_key: str
    groq_model: str = "openai/gpt-oss-20b"

    # JWT Authentication
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(
        default=30,
        gt=0,
        le=1440,
    )

        # Authentication cookie settings
    auth_cookie_name: str = "access_token"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    auth_cookie_path: str = "/"
    auth_cookie_domain: str | None = None
        # CSRF protection settings
    csrf_cookie_name: str = "csrf_token"
    csrf_header_name: str = "X-CSRF-Token"

        # Brevo transactional email
    brevo_api_key: str | None = None
    brevo_sender_email: str | None = None
    brevo_sender_name: str = "Enterprise RAG Platform"

    # OTP security
    otp_hash_secret: str
    otp_expiry_minutes: int = 10
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 60
    otp_max_sends_per_hour: int = 5

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    test_redis_url: str = "redis://localhost:6379/1"

    # Test database - restricted application account
    test_database_url: str | None = None

    # Test database - privileged migration account
    test_migration_database_url: str | None = None

    # Validate Redis URLs while preserving string types
    @field_validator("redis_url", "test_redis_url")
    @classmethod
    def validate_redis_urls(cls, value: str) -> str:
        TypeAdapter(RedisDsn).validate_python(value)
        return value

    @model_validator(mode="after")
    def validate_production_configuration(self):

        # Production environment safeguards
        if self.environment == "production":

            # Debug must be disabled
            if self.debug:
                raise ValueError(
                    "DEBUG must be False in production."
                )

                        # Authentication cookie security
            if not self.auth_cookie_secure:
                raise ValueError(
                    "Authentication cookies must use Secure=True in production."
                )

            if (
                self.auth_cookie_samesite == "none"
                and not self.auth_cookie_secure
            ):
                raise ValueError(
                    "SameSite=None requires Secure=True."
                )

            # Validate production database host
            database = make_url(self.database_url)

            local_hosts = {
                "localhost",
                "127.0.0.1",
                "::1",
            }

            if (
                database.host is None
                or database.host.lower() in local_hosts
            ):
                raise ValueError(
                    "Production database must use a non-local host."
                )

            # Prevent production from using a test database
            if (
                database.database
                and database.database.lower().endswith("_test")
            ):
                raise ValueError(
                    "Production cannot use a test database."
                )

            # Reject placeholder JWT secrets
            if self.jwt_secret_key.lower().startswith(
                ("replace_", "your_", "change_me")
            ):
                raise ValueError(
                    "A placeholder JWT secret is not allowed in production."
                )

            # Require a separate migration database URL
            if not self.migration_database_url:
                raise ValueError(
                    "MIGRATION_DATABASE_URL is required in production."
                )

            if self.migration_database_url == self.database_url:
                raise ValueError(
                    "Production application and migration database "
                    "credentials must be separate."
                )

        # Testing environment safeguards
        if self.environment == "testing":

            # Require a test database URL
            if not self.test_database_url:
                raise ValueError(
                    "TEST_DATABASE_URL is required in testing."
                )

            test_database = make_url(self.test_database_url)

            # Prevent reuse of development database
            if self.test_database_url == self.database_url:
                raise ValueError(
                    "Testing and development database URLs must differ."
                )

            # Require the test database naming convention
            if (
                not test_database.database
                or not test_database.database.lower().endswith("_test")
            ):
                raise ValueError(
                    "Testing database name must end with '_test'."
                )

            # Validate Redis isolation
            test_redis = TypeAdapter(RedisDsn).validate_python(
                self.test_redis_url
            )

            development_redis = TypeAdapter(RedisDsn).validate_python(
                self.redis_url
            )

            # Prevent testing from using the development Redis instance/database
            if (
                test_redis.host == development_redis.host
                and test_redis.port == development_redis.port
                and test_redis.path == development_redis.path
            ):
                raise ValueError(
                    "Testing and development Redis databases must differ."
                )

        return self


settings = Settings()
