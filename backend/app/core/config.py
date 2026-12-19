from typing import Optional
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_DEFAULT_SECRETS = {
    "parakh-super-secret-key-change-in-production-0987654321",
    "change-me",
    "secret",
}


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

    # Security & JWT
    SECRET_KEY: str = "parakh-super-secret-key-change-in-production-0987654321"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours
    # Assessment Engine Selection ("mock" or "ml")
    ASSESSMENT_ENGINE: str = "mock"

    # ML Inference Pipeline Configuration
    ML_MANIFEST_PATH: Optional[str] = None
    ML_DATASET_PATH: Optional[str] = None
    ML_PREPROCESSOR_PATH: Optional[str] = None

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.APP_ENV.lower().strip() == "production":
            if self.SECRET_KEY in _INSECURE_DEFAULT_SECRETS or len(self.SECRET_KEY) < 32:
                raise ValueError(
                    "In production (APP_ENV=production), SECRET_KEY must be set to a strong, "
                    "non-default value of at least 32 characters."
                )
        return self


settings = Settings()
