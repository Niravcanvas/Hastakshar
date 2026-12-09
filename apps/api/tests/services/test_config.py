from __future__ import annotations

from uuid import uuid4

import httpx
import pytest

from app import deps as app_deps
from app.config import Settings, get_settings, validate_settings
from app.main import create_app
from app.routes import turn as turn_routes
from app.services import ServiceError, llm, otp, speech, storage


def test_settings_defaults_and_admin_phones_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_PHONES", " +919999999999 , +918888888888 , ")
    cfg = Settings(_env_file=None)
    assert cfg.app_env == "development"
    assert cfg.session_ttl_seconds == 86400
    assert cfg.groq_model == "qwen/qwen3.8-27b"
    assert cfg.groq_stt_model == "whisper-large-v3-turbo"
    assert cfg.sarvam_tts_lang_param == "target_language_code"
    assert cfg.stt_min_confidence == 0.5
    assert cfg.max_audio_bytes == 2097152
    assert cfg.max_photo_bytes == 8388608
    assert cfg.admin_phones == {"+919999999999", "+918888888888"}

    monkeypatch.setenv("ADMIN_PHONES", "")
    empty_cfg = Settings(_env_file=None)
    assert empty_cfg.admin_phones == set()


def test_validate_settings_production_guards() -> None:
    validate_settings(Settings(_env_file=None, app_env="development", demo_mode=True))
    validate_settings(Settings(_env_file=None, app_env="test", demo_mode=True))
    validate_settings(
        Settings(
            _env_file=None,
            app_env="production",
            demo_mode=False,
            jwt_secret="super-secret-prod-key",
        )
    )

    with pytest.raises(ValueError, match="DEMO_MODE"):
        validate_settings(
            Settings(
                _env_file=None,
                app_env="production",
                demo_mode=True,
                jwt_secret="super-secret-prod-key",
            )
        )

    with pytest.raises(ValueError, match="JWT_SECRET"):
        validate_settings(
            Settings(
                _env_file=None,
                app_env="production",
                demo_mode=False,
                jwt_secret="change-me",
            )
        )


def test_service_packages_export_exact_spec_symbols() -> None:
    assert set(llm.__all__) == {"LLM", "GroqLLM", "LLMUnavailable", "LLMInvalidOutput"}
    assert set(speech.__all__) == {
        "STT",
        "TTS",
        "Transcript",
        "Audio",
        "FallbackSTT",
        "SarvamSTT",
        "GroqWhisperSTT",
        "SarvamTTS",
        "SpeechUnavailable",
    }
    assert set(storage.__all__) == {
        "Storage",
        "S3Storage",
        "PresignedPut",
        "ObjectInfo",
        "key_for",
        "StorageError",
    }
    assert set(otp.__all__) == {"OTPProvider", "DemoModeOTP", "OTPUnavailable"}

    for err_cls in (
        llm.LLMUnavailable,
        llm.LLMInvalidOutput,
        speech.SpeechUnavailable,
        storage.StorageError,
        otp.OTPUnavailable,
    ):
        assert issubclass(err_cls, ServiceError)


async def test_create_app_calls_validate_settings_and_deps_wire_real_services(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    try:
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("DEMO_MODE", "true")
        monkeypatch.setenv("JWT_SECRET", "super-secret-prod-key")
        get_settings.cache_clear()
        with pytest.raises(ValueError, match="DEMO_MODE"):
            create_app()

        monkeypatch.setenv("DEMO_MODE", "false")
        monkeypatch.setenv("JWT_SECRET", "change-me")
        get_settings.cache_clear()
        with pytest.raises(ValueError, match="JWT_SECRET"):
            create_app()
    finally:
        get_settings.cache_clear()

    # Legacy fallback helpers must be removed from app.deps and turn.py.
    for removed_dep in (
        "setting_str",
        "setting_int",
        "setting_bool",
        "_instantiate_with_settings",
        "DEFAULT_DEMO_OTP",
        "DEFAULT_SESSION_TTL_SECONDS",
        "hash_otp",
    ):
        assert not hasattr(app_deps, removed_dep)
    for removed_turn in ("_resolve_dep", "_current_artisan", "_deps", "_redis_dep"):
        assert not hasattr(turn_routes, removed_turn)

    cfg = Settings(
        _env_file=None,
        app_env="test",
        demo_mode=True,
        demo_otp="987654",
        groq_api_key="groq-key",
        sarvam_api_key="sarvam-key",
    )
    async with httpx.AsyncClient() as client:
        llm_svc = app_deps.get_llm(cfg, client)
        stt_svc = app_deps.get_stt(cfg, client)
        tts_svc = app_deps.get_tts(cfg, client)
        assert isinstance(llm_svc, llm.GroqLLM)
        assert isinstance(stt_svc, speech.FallbackSTT)
        assert isinstance(stt_svc._primary, speech.SarvamSTT)
        assert isinstance(stt_svc._secondary, speech.GroqWhisperSTT)
        assert isinstance(tts_svc, speech.SarvamTTS)

    otp_svc = app_deps.get_otp(cfg)
    assert isinstance(otp_svc, otp.DemoModeOTP)
    assert otp_svc.code == "987654"

    aid = uuid4()
    pid = uuid4()
    key = app_deps.make_photo_key(aid, pid, "jpg")
    assert key.startswith(f"artisans/{aid}/pieces/{pid}/")
    assert key.endswith(".jpg")
