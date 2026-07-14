"""TTS provider interface.

Providers synthesize text to an audio file. Voice assignment is per channel
(channel config, Phase 3); engines just pass the voice through.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class TTSError(RuntimeError):
    pass


class TTSProvider(ABC):
    name: str

    @abstractmethod
    def synthesize(self, text: str, voice: str, out_path: Path) -> Path:
        """Render `text` to `out_path` (mp3). Raises TTSError on failure."""

    @abstractmethod
    def default_voice(self) -> str: ...


def get_tts_provider(name: str = "edge") -> TTSProvider:
    if name == "edge":
        from core.tts.edge import EdgeTTS

        return EdgeTTS()
    if name == "kokoro":
        from core.tts.kokoro import KokoroTTS

        return KokoroTTS()
    raise TTSError(f"unknown TTS provider {name!r}")
