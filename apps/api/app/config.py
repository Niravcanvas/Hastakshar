from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql://hastakshar:hastakshar@localhost:5432/hastakshar"
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint: str = "http://localhost:9000"
    s3_bucket: str = "hastakshar-media"
    s3_access_key: str = "hastakshar"
    s3_secret_key: str = "hastakshar-dev"
    groq_api_key: str = ""
    sarvam_api_key: str = ""
    jwt_secret: str = "change-me"
    provenance_key_path: str = ""
    demo_mode: bool = False
    next_public_api_url: str = "http://localhost:8000"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


settings = get_settings()
