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
from app.services.speech import GeminiSTT, GeminiTTS, SpeechUnavailable, Transcript
from app.services.speech.gemini import (
    GEMINI_INTERACTIONS_URL,
    TAMIL_STT_PROMPT,
    normalize_audio_mime,
    split_text_for_tts,
)


def _settings(*, api_key: str = "test-gemini-key") -> Settings:
    return Settings(
        _env_file=None,
        gemini_api_key=api_key,
        gemini_model="gemini-4-hydrogen",
        gemini_stt_model="gemini-3.5-transcribe",
        gemini_tts_model="gemini-3.8-flash-tts",
        gemini_tts_voice="Kore",
    )


def _make_wav_bytes(frames: bytes = b"\x00\x01" * 400) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(frames)
    return buf.getvalue()


def test_normalize_audio_mime_strips_codecs_and_maps_mp4() -> None:
    assert normalize_audio_mime("audio/webm;codecs=opus") == "audio/webm"
    assert normalize_audio_mime("audio/mp4; codecs=mp4a.40.2") == "audio/m4a"
    assert normalize_audio_mime("audio/mp4") == "audio/m4a"
    assert normalize_audio_mime("audio/ogg") == "audio/ogg"


async def test_gemini_stt_transcribe_request_and_response(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    attempts = 0
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert str(request.url) == GEMINI_INTERACTIONS_URL
        assert request.headers["x-goog-api-key"] == "test-gemini-key"
        body = json.loads(request.content.decode("utf-8"))
        seen_bodies.append(body)
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "1"})
        return httpx.Response(
            200,
            json={
                "steps": [
                    {
                        "type": "model_output",
                        "content": [{"type": "text", "text": "हा इकत पदर आहे"}],
                    }
                ]
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        stt = GeminiSTT(_settings(), client=client)
        transcript = await stt.transcribe(
            b"audio-bytes",
            content_type="audio/mp4;codecs=mp4a.40.2",
            lang_hint="mr-IN",
        )

    assert transcript == Transcript(
        text="हा इकत पदर आहे",
        lang="mr-IN",
        confidence=None,
        provider="gemini",
    )
    assert attempts == 2
    assert sleeps == [1.0]
    req = seen_bodies[0]
    assert req["model"] == "gemini-3.5-transcribe"
    assert req["input"] == [
        {
            "type": "audio",
            "data": base64.b64encode(b"audio-bytes").decode("ascii"),
            "mime_type": "audio/m4a",
        }
    ]
    assert req["generation_config"] == {
        "transcription_config": {"mode": {"type": "verbatim"}, "language_codes": ["mr-IN"]}
    }


async def test_gemini_stt_omits_language_codes_when_unknown_and_keeps_empty_text() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={"steps": [{"type": "model_output", "content": []}]},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        stt = GeminiSTT(_settings(), client=client)
        transcript = await stt.transcribe(
            b"silence",
            content_type="audio/webm;codecs=opus",
            lang_hint=None,
        )

    assert transcript.text == ""
    assert transcript.lang == "unknown"
    assert transcript.provider == "gemini"
    assert seen_bodies[0]["generation_config"] == {
        "transcription_config": {"mode": {"type": "verbatim"}}
    }


async def test_gemini_stt_tamil_uses_gemini_4_hydrogen() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={
                "steps": [
                    {
                        "type": "model_output",
                        "content": [{"type": "text", "text": "இது காஞ்சிபுரம் பட்டு"}],
                    }
                ]
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        stt = GeminiSTT(_settings(), client=client)
        transcript = await stt.transcribe(
            b"tamil-audio",
            content_type="audio/wav",
            lang_hint="ta-IN",
        )

    assert transcript.text == "இது காஞ்சிபுரம் பட்டு"
    assert transcript.lang == "ta-IN"
    assert transcript.provider == "gemini"
    req = seen_bodies[0]
    assert req["model"] == "gemini-4-hydrogen"
    assert req["generation_config"] == {"thinking_level": "low"}
    assert req["input"] == [
        {
            "type": "audio",
            "data": base64.b64encode(b"tamil-audio").decode("ascii"),
            "mime_type": "audio/wav",
        },
        {"type": "text", "text": TAMIL_STT_PROMPT},
    ]


async def test_gemini_stt_bad_payload_raises_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        with pytest.raises(SpeechUnavailable):
            await GeminiSTT(_settings(), client=client).transcribe(
                b"audio", content_type="audio/webm"
            )


async def test_gemini_missing_key_raises_unavailable() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        with pytest.raises(SpeechUnavailable):
            await GeminiSTT(_settings(api_key=""), client=client).transcribe(
                b"x", content_type="audio/webm"
            )
        with pytest.raises(SpeechUnavailable):
            await GeminiTTS(_settings(api_key=""), client=client).synthesize(
                "hello", lang="hi-IN"
            )
    assert called is False


async def test_gemini_tts_synthesize_and_splitting(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_sleep(delay: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    wav_part = _make_wav_bytes()
    encoded_wav = base64.b64encode(wav_part).decode("ascii")
    requests_seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == GEMINI_INTERACTIONS_URL
        assert request.headers["x-goog-api-key"] == "test-gemini-key"
        body = json.loads(request.content.decode("utf-8"))
        requests_seen.append(body)
        if len(requests_seen) == 1:
            return httpx.Response(429, headers={"Retry-After": "0.5"})
        return httpx.Response(
            200,
            json={
                "steps": [
                    {
                        "type": "model_output",
                        "content": [{"type": "audio", "data": encoded_wav}],
                    }
                ]
            },
        )

    s1 = ("यह हाथ से बनी इकत साड़ी है। " * 70).strip()
    s2 = ("इसकी बुनाई में तीन दिन लगे। " * 70).strip()
    long_text = f"{s1} {s2}"
    assert len(long_text) > 2500

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        tts = GeminiTTS(_settings(), client=client)
        audio = await tts.synthesize(long_text, lang="hi-IN")

    assert len(requests_seen) == 3
    for req in requests_seen:
        assert req["model"] == "gemini-3.8-flash-tts"
        assert req["response_format"] == {"type": "audio"}
        assert req["generation_config"] == {"speech_config": [{"voice": "Kore"}]}
        assert req["input"][0]["type"] == "user_input"
    assert audio.content_type == "audio/wav"
    assert audio.duration_ms == 33
    with wave.open(io.BytesIO(audio.data), "rb") as combined:
        assert combined.getnframes() == 800


async def test_gemini_tts_bad_payload_raises_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "steps": [
                    {
                        "type": "model_output",
                        "content": [{"type": "audio", "data": "!!!"}],
                    }
                ]
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        with pytest.raises(SpeechUnavailable):
            await GeminiTTS(_settings(), client=client).synthesize("hello", lang="hi-IN")


def test_split_text_for_tts_handles_long_sentence_without_punctuation() -> None:
    long_unpunctuated = " ".join(["handloom"] * 400)
    chunks = split_text_for_tts(long_unpunctuated, max_chars=2500)
    assert len(chunks) == 2
    assert all(len(chunk) <= 2500 for chunk in chunks)
