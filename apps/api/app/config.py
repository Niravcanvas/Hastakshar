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
    gemini_api_key: str = ""
    gemini_model: str = "gemini-4-hydrogen"
    gemini_stt_model: str = "gemini-3.5-transcribe"
    gemini_tts_model: str = "gemini-3.8-flash-tts"
    gemini_tts_voice: str = "Kore"
    llm_provider: Literal["gemini", "groq"] = "gemini"
    stt_provider: Literal["gemini", "faster_whisper"] = "gemini"
    tts_provider: Literal["gemini", "none"] = "gemini"
    groq_api_key: str = ""
    groq_model: str = "qwen/qwen3.8-27b"
    whisper_model: str = "base"
    whisper_compute_type: str = "int8"
    stt_min_confidence: float = 0.5
    max_audio_bytes: int = 2097152
    max_photo_bytes: int = 8388608
    jwt_secret: str = "change-me"
    provenance_key_path: str = ""
    demo_mode: bool = False
    demo_otp: str = ""
    otp_provider: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    msg91_auth_key: str = ""
    msg91_template_id: str = ""
    msg91_sender_id: str = ""
    trusted_proxies: Annotated[list[str], NoDecode] = Field(default_factory=list)
    admin_phones: Annotated[set[str], NoDecode] = Field(default_factory=set)
    session_ttl_seconds: int = 86400
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    ondc_sandbox_enabled: bool = False
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    next_public_api_url: str = "http://localhost:8000"
    web_origin: str = "http://localhost:3000"

    @field_validator("trusted_proxies", mode="before")
    @classmethod
    def _parse_trusted_proxies(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("trusted_proxies JSON must be a list")
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in stripped.split(",") if item.strip()]
        if isinstance(value, (set, frozenset, list, tuple)):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError("trusted_proxies must be a comma-separated string or collection")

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
    rzp_key = cfg.razorpay_key_id.strip()
    if rzp_key and not rzp_key.startswith("rzp_test_"):
        raise ValueError("RAZORPAY_KEY_ID must start with rzp_test_ (test mode only)")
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
