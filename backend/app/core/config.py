from typing import Optional
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_DEFAULT_SECRETS = {
    "parakh-super-secret-key-change-in-production-0987654321",
    "change-me",
    "changeme",
    "secret",
    "dev-secret",
    "test-secret",
}

_PREDICTABLE_SECRET_SUBSTRINGS = (
    "change-in-production",
    "change_in_production",
    "changeme",
    "change-me",
    "placeholder",
    "example",
    "password",
    "qwerty",
    "123456",
    "098765",
    "default-secret",
    "default_secret",
    "super-secret",
    "super_secret",
    "test-secret",
    "dev-secret",
)


def _is_weak_secret(key: str) -> bool:
    """Reject default, short, repeated-character, or predictable secrets."""
    lowered = key.lower()
    if key in _INSECURE_DEFAULT_SECRETS or len(key) < 32:
        return True
    if len(set(key)) < 10:
        return True
    if any(token in lowered for token in _PREDICTABLE_SECRET_SUBSTRINGS):
        return True
    # Reject simple repeated chunk patterns (e.g., "abcabcabc...")
    for period in range(1, 9):
        chunk = key[:period]
        if chunk * (len(key) // period) == key[: period * (len(key) // period)]:
            return True
    return False

_INSECURE_PROD_DB_MARKERS = (
    "parakh:parakh_password@",
    "postgres:postgres@",
    "localhost:5432/parakh",
    "127.0.0.1:5432/parakh",
)


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "CREDORA API"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    VERSION: str = "0.1.0"

    # Database
    DATABASE_URL: str = (
        "postgresql+psycopg://parakh:parakh_password@localhost:5432/parakh"
    )
    DB_POOL_SIZE: int = 1
    DB_MAX_OVERFLOW: int = 0
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800

    # Security & JWT
    SECRET_KEY: str = "parakh-super-secret-key-change-in-production-0987654321"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours
    CORS_ORIGINS: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:3001,http://127.0.0.1:3001"
    )
    ENABLE_API_DOCS: Optional[bool] = None
    # Assessment Engine Selection ("mock" or "ml")
    ASSESSMENT_ENGINE: str = "mock"

    # Student Assessment Configuration
    MAX_LIQUIDITY_EVIDENCE_AGE_DAYS: int = 90

    # ML Inference Pipeline Configuration
    ML_MODEL_PATH: Optional[str] = None
    ML_MANIFEST_PATH: Optional[str] = None
    ML_DATASET_PATH: Optional[str] = None
    ML_PREPROCESSOR_PATH: Optional[str] = None

    def get_cors_origins(self) -> list[str]:
        """Parse comma-separated CORS_ORIGINS into a clean list."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.JWT_ALGORITHM != "HS256":
            raise ValueError("JWT_ALGORITHM must be 'HS256'.")

        # Normalize PostgreSQL driver prefix for SQLAlchemy + psycopg v3 in all environments
        raw_db_url = (self.DATABASE_URL or "").strip()
        if raw_db_url.startswith("postgres://"):
            self.DATABASE_URL = "postgresql+psycopg://" + raw_db_url[len("postgres://") :]
        elif raw_db_url.startswith("postgresql://"):
            self.DATABASE_URL = "postgresql+psycopg://" + raw_db_url[len("postgresql://") :]

        if self.APP_ENV.lower().strip() == "production":
            if self.DEBUG:
                raise ValueError("In production (APP_ENV=production), DEBUG must be False.")

            key = (self.SECRET_KEY or "").strip()
            if _is_weak_secret(key):
                raise ValueError(
                    "In production (APP_ENV=production), SECRET_KEY must be explicitly set "
                    "to a strong, non-default, non-predictable secret of at least 32 characters."
                )

            db_url = (self.DATABASE_URL or "").strip()
            if not db_url:
                raise ValueError(
                    "In production (APP_ENV=production), DATABASE_URL must be explicitly configured."
                )
            if db_url.lower().startswith("sqlite"):
                raise ValueError(
                    "In production (APP_ENV=production), DATABASE_URL must not use SQLite."
                )
            if db_url.startswith("postgres://"):
                db_url = "postgresql+psycopg://" + db_url[len("postgres://") :]
            elif db_url.startswith("postgresql://"):
                db_url = "postgresql+psycopg://" + db_url[len("postgresql://") :]
            self.DATABASE_URL = db_url
            if any(marker in db_url for marker in _INSECURE_PROD_DB_MARKERS):
                raise ValueError(
                    "In production (APP_ENV=production), DATABASE_URL must not use "
                    "development/default database credentials or localhost defaults."
                )

            if "*" in self.get_cors_origins():
                raise ValueError(
                    "In production (APP_ENV=production), CORS_ORIGINS must not contain '*'."
                )
        return self

    # Storage & Uploads
    UPLOAD_DIR: str = "/data/documents"
    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB


settings = Settings()
