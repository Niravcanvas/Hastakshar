from __future__ import annotations

from app.services.errors import SpeechUnavailable
from app.services.speech.base import STT, TTS, Audio, Transcript
from app.services.speech.fallback import FallbackSTT
from app.services.speech.groq_whisper import GroqWhisperSTT
from app.services.speech.sarvam import SarvamSTT, SarvamTTS

__all__ = [
    "STT",
    "TTS",
    "Transcript",
    "Audio",
    "FallbackSTT",
    "SarvamSTT",
    "GroqWhisperSTT",
    "SarvamTTS",
    "SpeechUnavailable",
]
