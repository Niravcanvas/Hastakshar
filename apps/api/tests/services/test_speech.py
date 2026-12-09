from __future__ import annotations

import asyncio
import base64
import io
import json
import wave
from typing import Any

import httpx
import pytest

from app.config import Settings
from app.services.speech import (
    FallbackSTT,
    GroqWhisperSTT,
    SarvamSTT,
    SarvamTTS,
    SpeechUnavailable,
    Transcript,
)
from app.services.speech.sarvam import split_text_for_tts
from app.services.speech.sarvam_api import (
    SARVAM_API_KEY_HEADER,
    SARVAM_STT_URL,
    SARVAM_TTS_URL,
)


def _settings(
    *,
    sarvam_key: str = "test-sarvam-key",
    groq_key: str = "test-groq-key",
    tts_lang_param: str = "target_language_code",
) -> Settings:
    return Settings(
        _env_file=None,
        sarvam_api_key=sarvam_key,
        groq_api_key=groq_key,
        sarvam_stt_model="saaras:v3",
        sarvam_tts_model="bulbul:v4",
        sarvam_tts_speaker="anushka",
        sarvam_tts_lang_param=tts_lang_param,
        groq_stt_model="whisper-large-v3-turbo",
    )


def _make_wav_bytes(frames: bytes = b"\x00\x01" * 400) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(8000)
        wav.writeframes(frames)
    return buf.getvalue()


async def test_sarvam_stt_success_and_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert str(request.url) == SARVAM_STT_URL
        assert request.headers[SARVAM_API_KEY_HEADER] == "test-sarvam-key"
        raw_body = request.content.decode("latin1")
        assert 'name="model"' in raw_body
        assert "saaras:v3" in raw_body
        assert 'name="mode"' in raw_body
        assert "transcribe" in raw_body
        assert 'name="language_code"' in raw_body
        assert "mr-IN" in raw_body
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "1"})
        if attempts == 2:
            return httpx.Response(502)
        return httpx.Response(
            200,
            json={
                "transcript": "हा इकत पदर आहे",
                "language_code": "mr-IN",
                "language_probability": 0.91,
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        stt = SarvamSTT(_settings(), client=client)
        transcript = await stt.transcribe(
            b"audio-bytes", content_type="audio/webm", lang_hint="mr-IN"
        )

    assert transcript == Transcript(
        text="हा इकत पदर आहे",
        lang="mr-IN",
        confidence=0.91,
        provider="sarvam",
    )
    assert attempts == 3
    assert sleeps[0] == 1.0


async def test_sarvam_and_groq_missing_keys_raise_unavailable() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        with pytest.raises(SpeechUnavailable):
            await SarvamSTT(_settings(sarvam_key=""), client=client).transcribe(
                b"x", content_type="audio/webm"
            )
        with pytest.raises(SpeechUnavailable):
            await GroqWhisperSTT(_settings(groq_key=""), client=client).transcribe(
                b"x", content_type="audio/webm"
            )
        with pytest.raises(SpeechUnavailable):
            await SarvamTTS(_settings(sarvam_key=""), client=client).synthesize(
                "hello", lang="hi-IN"
            )
    assert called is False


async def test_groq_whisper_stt_success_and_5xx_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_sleep(delay: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert str(request.url) == "https://api.groq.com/openai/v1/audio/transcriptions"
        assert request.headers["Authorization"] == "Bearer test-groq-key"
        raw_body = request.content.decode("latin1")
        assert "whisper-large-v3-turbo" in raw_body
        assert "verbose_json" in raw_body
        if attempts == 1:
            return httpx.Response(500)
        return httpx.Response(
            200,
            json={
                "text": "यह जामदानी साड़ी है",
                "language": "hi",
                "segments": [{"avg_logprob": -0.2}],
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        stt = GroqWhisperSTT(_settings(), client=client)
        transcript = await stt.transcribe(b"wav", content_type="audio/wav", lang_hint="hi-IN")

    assert transcript.text == "यह जामदानी साड़ी है"
    assert transcript.lang == "hi"
    assert transcript.provider == "groq_whisper"
    assert transcript.confidence is not None and 0.8 < transcript.confidence < 0.85


async def test_fallback_stt_order_and_low_confidence_passthrough() -> None:
    calls: list[str] = []

    class _PrimaryLowConf:
        async def transcribe(
            self, audio: bytes, *, content_type: str, lang_hint: str | None = None
        ) -> Transcript:
            calls.append("primary")
            return Transcript(text="हम्म", lang="hi-IN", confidence=0.15, provider="sarvam")

    class _Secondary:
        async def transcribe(
            self, audio: bytes, *, content_type: str, lang_hint: str | None = None
        ) -> Transcript:
            calls.append("secondary")
            return Transcript(
                text="fallback", lang="hi-IN", confidence=0.9, provider="groq_whisper"
            )

    # Low confidence must be returned directly to caller, NOT trigger fallback.
    low_conf = await FallbackSTT(_PrimaryLowConf(), _Secondary()).transcribe(
        b"audio", content_type="audio/webm"
    )
    assert low_conf.confidence == 0.15
    assert calls == ["primary"]

    calls.clear()

    class _PrimaryError:
        async def transcribe(
            self, audio: bytes, *, content_type: str, lang_hint: str | None = None
        ) -> Transcript:
            calls.append("primary")
            raise SpeechUnavailable("sarvam down")

    fallback_res = await FallbackSTT(_PrimaryError(), _Secondary()).transcribe(
        b"audio", content_type="audio/webm"
    )
    assert fallback_res.provider == "groq_whisper"
    assert calls == ["primary", "secondary"]


@pytest.mark.parametrize("lang_param", ["target_language_code", "language_code"])
async def test_sarvam_tts_lang_param_and_splitting(
    lang_param: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_sleep(delay: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    wav_part = _make_wav_bytes()
    encoded_wav = base64.b64encode(wav_part).decode("ascii")
    requests_seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == SARVAM_TTS_URL
        assert request.headers[SARVAM_API_KEY_HEADER] == "test-sarvam-key"
        body = json.loads(request.content.decode("utf-8"))
        requests_seen.append(body)
        if len(requests_seen) == 1:
            return httpx.Response(429, headers={"Retry-After": "0.5"})
        return httpx.Response(200, json={"audios": [encoded_wav]})

    s1 = ("यह हाथ से बनी इकत साड़ी है। " * 70).strip()
    s2 = ("इसकी बुनाई में तीन दिन लगे। " * 70).strip()
    long_text = f"{s1} {s2}"
    assert len(long_text) > 2500

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        tts = SarvamTTS(_settings(tts_lang_param=lang_param), client=client)
        audio = await tts.synthesize(long_text, lang="hi-IN")

    # 1 initial 429 retry + 2 chunks = 3 HTTP requests; 2 successful chunk payloads
    assert len(requests_seen) >= 3
    sent_texts = [req["text"] for req in requests_seen[1:]]
    assert len(sent_texts) == 2
    assert all(len(chunk) <= 2500 for chunk in sent_texts)
    assert all(req[lang_param] == "hi-IN" for req in requests_seen)
    assert all(req["model"] == "bulbul:v4" for req in requests_seen)
    assert all(req["speaker"] == "anushka" for req in requests_seen)
    assert audio.content_type == "audio/wav"
    assert audio.duration_ms == 100
    with wave.open(io.BytesIO(audio.data), "rb") as combined:
        assert combined.getnframes() == 800


def test_split_text_for_tts_handles_long_sentence_without_punctuation() -> None:
    long_unpunctuated = " ".join(["handloom"] * 400)
    chunks = split_text_for_tts(long_unpunctuated, max_chars=2500)
    assert len(chunks) == 2
    assert all(len(chunk) <= 2500 for chunk in chunks)
