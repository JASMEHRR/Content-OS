"""faster-whisper transcription with word timestamps.

Model loads lazily on first use (the ~500MB download happens then, cached
under the data dir so it survives venv rebuilds). CPU int8 by default on
this machine; CONTENTOS_WHISPER_DEVICE=cuda opts into GPU.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from core.config import get_settings
from core.media.captions import Word

log = logging.getLogger("core.transcribe")

_model = None
_model_key: tuple | None = None


def _get_model():
    global _model, _model_key
    model_size = os.environ.get("CONTENTOS_WHISPER_MODEL", "small")
    device = os.environ.get("CONTENTOS_WHISPER_DEVICE", "cpu")
    compute = "int8" if device == "cpu" else "float16"
    key = (model_size, device)
    if _model is None or _model_key != key:
        from faster_whisper import WhisperModel  # lazy: heavy import

        download_root = get_settings().data_dir / "models" / "whisper"
        download_root.mkdir(parents=True, exist_ok=True)
        log.info("Loading whisper model %s on %s (%s)", model_size, device, compute)
        _model = WhisperModel(
            model_size, device=device, compute_type=compute,
            download_root=str(download_root),
        )
        _model_key = key
    return _model


def transcribe_words(audio: Path, language: str | None = "en") -> list[Word]:
    """Transcribe an audio/video file to word-level timestamps."""
    if not audio.exists():
        raise FileNotFoundError(audio)
    segments, _info = _get_model().transcribe(
        str(audio), word_timestamps=True, language=language,
    )
    words: list[Word] = []
    for segment in segments:
        for w in segment.words or []:
            words.append(Word(text=w.word.strip(), start=w.start, end=w.end))
    return words
