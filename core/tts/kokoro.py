"""Kokoro TTS slot: registered provider, implementation arrives when local
TTS is wanted (Edge-TTS outage or quality upgrade)."""

from __future__ import annotations

from pathlib import Path

from core.tts.base import TTSError, TTSProvider


class KokoroTTS(TTSProvider):
    name = "kokoro"

    def default_voice(self) -> str:
        return "af_heart"

    def synthesize(self, text: str, voice: str, out_path: Path) -> Path:
        raise TTSError(
            "Kokoro TTS is a registered slot but not installed. "
            "Use provider 'edge', or install Kokoro and implement this provider."
        )
