from __future__ import annotations

import io
import re
import wave

import httpx

from app.config import Settings
from app.services._http import DEFAULT_TIMEOUT_SECONDS, post_with_retries
from app.services.errors import SpeechUnavailable
from app.services.speech import sarvam_api
from app.services.speech.base import Audio, Transcript

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।॥])\s+|\n+")


def _split_oversized_unit(unit: str, max_chars: int) -> list[str]:
    words = unit.split()
    if not words:
        return [unit[i : i + max_chars] for i in range(0, len(unit), max_chars)]

    chunks: list[str] = []
    current = ""
    for word in words:
        if len(word) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(word[i : i + max_chars] for i in range(0, len(word), max_chars))
            continue
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = word
    if current:
        chunks.append(current)
    return chunks


def split_text_for_tts(text: str, max_chars: int = sarvam_api.TTS_MAX_CHARS) -> list[str]:
    """Split text at sentence boundaries so every chunk is at most max_chars characters."""
    stripped = text.strip()
    if not stripped:
        raise SpeechUnavailable("TTS text must not be empty")
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if len(stripped) <= max_chars:
        return [stripped]

    sentences = [part.strip() for part in _SENTENCE_SPLIT_RE.split(stripped) if part.strip()]
    chunks: list[str] = []
    current = ""

    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_oversized_unit(sentence, max_chars))
            continue

        candidate = sentence if not current else f"{current} {sentence}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = sentence

    if current:
        chunks.append(current)
    return chunks


def _wav_duration_ms(data: bytes) -> int | None:
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            framerate = wav.getframerate()
            if framerate <= 0:
                return None
            return int(wav.getnframes() * 1000 / framerate)
    except (wave.Error, EOFError):
        return None


def _join_audio_chunks(chunks: list[bytes]) -> tuple[bytes, int | None]:
    if len(chunks) == 1:
        return chunks[0], _wav_duration_ms(chunks[0])

    try:
        params: tuple[int, int, int, str] | None = None
        frames_list: list[bytes] = []
        total_frames = 0
        framerate = 0

        for chunk in chunks:
            with wave.open(io.BytesIO(chunk), "rb") as wav:
                chunk_params = (
                    wav.getnchannels(),
                    wav.getsampwidth(),
                    wav.getframerate(),
                    wav.getcomptype(),
                )
                if params is None:
                    params = chunk_params
                    framerate = wav.getframerate()
                elif params != chunk_params:
                    return b"".join(chunks), None
                total_frames += wav.getnframes()
                frames_list.append(wav.readframes(wav.getnframes()))

        if params is None:
            return b"", None

        out = io.BytesIO()
        with wave.open(out, "wb") as combined:
            combined.setnchannels(params[0])
            combined.setsampwidth(params[1])
            combined.setframerate(params[2])
            combined.writeframes(b"".join(frames_list))
        duration_ms = int(total_frames * 1000 / framerate) if framerate > 0 else None
        return out.getvalue(), duration_ms
    except (wave.Error, EOFError):
        return b"".join(chunks), None


class SarvamSTT:
    """Sarvam speech-to-text client."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._api_key = settings.sarvam_api_key.strip()
        self._client = client
        self._timeout = DEFAULT_TIMEOUT_SECONDS

    async def transcribe(
        self,
        audio: bytes,
        *,
        content_type: str,
        lang_hint: str | None = None,
    ) -> Transcript:
        """Transcribe audio using Sarvam STT."""
        if not self._api_key:
            raise SpeechUnavailable("SARVAM_API_KEY is not configured")

        files, data = sarvam_api.build_stt_multipart(
            audio,
            content_type=content_type,
            lang_hint=lang_hint,
            settings=self._settings,
        )
        response = await post_with_retries(
            url=sarvam_api.SARVAM_STT_URL,
            provider=sarvam_api.SARVAM_PROVIDER_NAME,
            step="speech.stt.sarvam",
            error_cls=SpeechUnavailable,
            client=self._client,
            headers={sarvam_api.SARVAM_API_KEY_HEADER: self._api_key},
            data=data,
            files=files,
            timeout=self._timeout,
        )
        try:
            payload = response.json()
        except ValueError as exc:
            raise SpeechUnavailable("Sarvam STT returned invalid JSON") from exc

        return sarvam_api.parse_stt_response(payload, lang_hint=lang_hint)


class SarvamTTS:
    """Sarvam text-to-speech client with sentence chunking."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._api_key = settings.sarvam_api_key.strip()
        self._client = client
        self._timeout = DEFAULT_TIMEOUT_SECONDS

    async def synthesize(self, text: str, *, lang: str) -> Audio:
        """Synthesize speech audio from text via Sarvam TTS, splitting past 2,500 chars."""
        if not self._api_key:
            raise SpeechUnavailable("SARVAM_API_KEY is not configured")

        chunks = split_text_for_tts(text, max_chars=sarvam_api.TTS_MAX_CHARS)
        audio_parts: list[bytes] = []

        for chunk in chunks:
            body = sarvam_api.build_tts_payload(chunk, lang=lang, settings=self._settings)
            response = await post_with_retries(
                url=sarvam_api.SARVAM_TTS_URL,
                provider=sarvam_api.SARVAM_PROVIDER_NAME,
                step="speech.tts.sarvam",
                error_cls=SpeechUnavailable,
                client=self._client,
                headers={sarvam_api.SARVAM_API_KEY_HEADER: self._api_key},
                json_body=body,
                timeout=self._timeout,
            )
            try:
                payload = response.json()
            except ValueError as exc:
                raise SpeechUnavailable("Sarvam TTS returned invalid JSON") from exc
            audio_parts.append(sarvam_api.parse_tts_response(payload))

        audio_bytes, duration_ms = _join_audio_chunks(audio_parts)
        return Audio(
            data=audio_bytes,
            content_type=sarvam_api.TTS_DEFAULT_CONTENT_TYPE,
            duration_ms=duration_ms,
        )
