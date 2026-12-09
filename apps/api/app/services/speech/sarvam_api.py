from __future__ import annotations

import base64
import binascii
from typing import Any

from app.config import Settings
from app.services.errors import SpeechUnavailable
from app.services.speech.base import Transcript, audio_filename

# All Sarvam endpoints, headers, field names, and settings lookups live in this module.
# Note: live Sarvam API calls are unverified until real API keys are configured.
SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
SARVAM_API_KEY_HEADER = "api-subscription-key"
SARVAM_PROVIDER_NAME = "sarvam"

STT_FILE_FIELD = "file"
STT_MODEL_FIELD = "model"
STT_MODE_FIELD = "mode"
STT_MODE_VALUE = "transcribe"
STT_LANG_FIELD = "language_code"

STT_RESPONSE_TEXT_FIELD = "transcript"
STT_RESPONSE_TEXT_FALLBACK_FIELD = "text"
STT_RESPONSE_LANG_FIELD = "language_code"
STT_RESPONSE_LANG_FALLBACK_FIELD = "language"
STT_RESPONSE_CONFIDENCE_FIELD = "language_probability"
STT_RESPONSE_CONFIDENCE_FALLBACK_FIELD = "confidence"

TTS_TEXT_FIELD = "text"
TTS_MODEL_FIELD = "model"
TTS_SPEAKER_FIELD = "speaker"
TTS_DEFAULT_LANG_PARAM = "target_language_code"
TTS_RESPONSE_AUDIOS_FIELD = "audios"
TTS_DEFAULT_CONTENT_TYPE = "audio/wav"
TTS_MAX_CHARS = 2500


def stt_model(settings: Settings) -> str:
    """Return the configured Sarvam STT model name."""
    return settings.sarvam_stt_model


def tts_model(settings: Settings) -> str:
    """Return the configured Sarvam TTS model name."""
    return settings.sarvam_tts_model


def tts_speaker(settings: Settings) -> str:
    """Return the configured Sarvam TTS speaker name."""
    return settings.sarvam_tts_speaker


def tts_lang_param(settings: Settings) -> str:
    """Return the Sarvam TTS request field name for the language code."""
    return settings.sarvam_tts_lang_param.strip() or TTS_DEFAULT_LANG_PARAM


def build_stt_multipart(
    audio: bytes,
    *,
    content_type: str,
    lang_hint: str | None,
    settings: Settings,
) -> tuple[dict[str, tuple[str, bytes, str]], dict[str, str]]:
    """Build multipart files and form data for Sarvam STT."""
    files = {
        STT_FILE_FIELD: (audio_filename(content_type), audio, content_type),
    }
    data: dict[str, str] = {
        STT_MODEL_FIELD: stt_model(settings),
        STT_MODE_FIELD: STT_MODE_VALUE,
    }
    if lang_hint:
        data[STT_LANG_FIELD] = lang_hint
    return files, data


def parse_stt_response(payload: Any, *, lang_hint: str | None) -> Transcript:
    """Parse a Sarvam STT JSON response into a Transcript model."""
    if not isinstance(payload, dict):
        raise SpeechUnavailable("Malformed Sarvam STT response payload")

    if STT_RESPONSE_TEXT_FIELD in payload:
        raw_text = payload[STT_RESPONSE_TEXT_FIELD]
    elif STT_RESPONSE_TEXT_FALLBACK_FIELD in payload:
        raw_text = payload[STT_RESPONSE_TEXT_FALLBACK_FIELD]
    else:
        raise SpeechUnavailable("Sarvam STT response missing transcript text")

    if not isinstance(raw_text, str):
        raise SpeechUnavailable("Sarvam STT transcript must be a string")

    raw_lang = (
        payload.get(STT_RESPONSE_LANG_FIELD)
        or payload.get(STT_RESPONSE_LANG_FALLBACK_FIELD)
        or lang_hint
        or "unknown"
    )
    if not isinstance(raw_lang, str):
        raise SpeechUnavailable("Sarvam STT language must be a string")

    raw_conf = payload.get(STT_RESPONSE_CONFIDENCE_FIELD)
    if raw_conf is None:
        raw_conf = payload.get(STT_RESPONSE_CONFIDENCE_FALLBACK_FIELD)

    confidence: float | None = None
    if raw_conf is not None:
        try:
            confidence = float(raw_conf)
        except (TypeError, ValueError) as exc:
            raise SpeechUnavailable("Sarvam STT confidence must be numeric") from exc

    return Transcript(
        text=raw_text.strip(),
        lang=raw_lang,
        confidence=confidence,
        provider=SARVAM_PROVIDER_NAME,
    )


def build_tts_payload(text: str, *, lang: str, settings: Settings) -> dict[str, Any]:
    """Build the JSON request body for Sarvam TTS."""
    return {
        TTS_TEXT_FIELD: text,
        tts_lang_param(settings): lang,
        TTS_MODEL_FIELD: tts_model(settings),
        TTS_SPEAKER_FIELD: tts_speaker(settings),
    }


def parse_tts_response(payload: Any) -> bytes:
    """Decode base64 audio bytes from audios[0] in a Sarvam TTS response."""
    if not isinstance(payload, dict):
        raise SpeechUnavailable("Malformed Sarvam TTS response payload")
    audios = payload.get(TTS_RESPONSE_AUDIOS_FIELD)
    if not isinstance(audios, list) or not audios:
        raise SpeechUnavailable("Sarvam TTS response missing audios[0]")
    encoded = audios[0]
    if not isinstance(encoded, str) or not encoded.strip():
        raise SpeechUnavailable("Sarvam TTS audios[0] must be a non-empty base64 string")
    try:
        return base64.b64decode(encoded.strip(), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SpeechUnavailable("Sarvam TTS audios[0] contains invalid base64") from exc
