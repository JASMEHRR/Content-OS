"""Edge-TTS provider (free, unofficial Microsoft endpoint).

Known fragility: Microsoft occasionally changes the endpoint; failures raise
TTSError so callers can surface a clear status instead of a stack trace.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from core.tts.base import TTSError, TTSProvider

log = logging.getLogger("core.tts")


class EdgeTTS(TTSProvider):
    name = "edge"

    def default_voice(self) -> str:
        return "en-US-ChristopherNeural"

    def synthesize(self, text: str, voice: str, out_path: Path) -> Path:
        text = text.strip()
        if not text:
            raise TTSError("empty text")
        out_path.parent.mkdir(parents=True, exist_ok=True)

        async def _run() -> None:
            import edge_tts  # lazy import

            communicate = edge_tts.Communicate(text, voice or self.default_voice())
            await communicate.save(str(out_path))

        try:
            asyncio.run(_run())
        except Exception as exc:
            raise TTSError(f"edge-tts synthesis failed: {exc}") from exc

        if not out_path.exists() or out_path.stat().st_size == 0:
            raise TTSError("edge-tts produced no audio")
        return out_path
