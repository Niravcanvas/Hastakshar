from __future__ import annotations

import pytest

from app.config import Settings, validate_settings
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
