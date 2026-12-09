from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql://hastakshar:hastakshar@localhost:5432/hastakshar"
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint: str = "http://localhost:9000"
    s3_bucket: str = "hastakshar-media"
    s3_access_key: str = "hastakshar"
    s3_secret_key: str = "hastakshar-dev"
    s3_region: str = "us-east-1"
    groq_api_key: str = ""
    groq_model: str = "qwen/qwen3.8-27b"
    groq_stt_model: str = "whisper-large-v3-turbo"
    sarvam_api_key: str = ""
    sarvam_stt_model: str = "saaras:v3"
    sarvam_tts_model: str = "bulbul:v4"
    sarvam_tts_speaker: str = "anushka"
    sarvam_tts_lang_param: str = "target_language_code"
    stt_min_confidence: float = 0.5
    max_audio_bytes: int = 2097152
    max_photo_bytes: int = 8388608
    jwt_secret: str = "change-me"
    provenance_key_path: str = ""
    demo_mode: bool = False
    demo_otp: str = ""
    admin_phones: Annotated[set[str], NoDecode] = Field(default_factory=set)
    session_ttl_seconds: int = 86400
    next_public_api_url: str = "http://localhost:8000"
    web_origin: str = "http://localhost:3000"

    @field_validator("admin_phones", mode="before")
    @classmethod
    def _parse_admin_phones(cls, value: object) -> set[str]:
        if value is None:
            return set()
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return set()
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("admin_phones JSON must be a list")
                return {str(item).strip() for item in parsed if str(item).strip()}
            return {item.strip() for item in stripped.split(",") if item.strip()}
        if isinstance(value, (set, frozenset, list, tuple)):
            return {str(item).strip() for item in value if str(item).strip()}
        raise ValueError("admin_phones must be a comma-separated string or collection")


def web_origins(cfg: Settings) -> list[str]:
    """Browser origins allowed to call the API, from a comma-separated setting."""
    return [item.strip().rstrip("/") for item in cfg.web_origin.split(",") if item.strip()]


def validate_settings(cfg: Settings) -> None:
    """Validate security-critical settings at application startup."""
    if "*" in web_origins(cfg):
        raise ValueError("WEB_ORIGIN must list exact origins, not *")
    if cfg.app_env == "production":
        if cfg.demo_mode:
            raise ValueError("DEMO_MODE cannot be enabled when APP_ENV=production")
        if not cfg.jwt_secret or cfg.jwt_secret == "change-me":
            raise ValueError("JWT_SECRET must be changed from default when APP_ENV=production")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


settings = get_settings()
