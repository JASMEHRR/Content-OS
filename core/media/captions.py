"""ASS subtitle generation (karaoke word-style + standard) and burn-in.

Karaoke style uses per-word \\k timing tags from whisper word timestamps.
Standard style groups words into short lines. Burn-in goes through ffmpeg's
subtitles filter (libass, present in the installed full build).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from core.media.ffmpeg import ProgressCallback, _safe_duration, run_ffmpeg


@dataclass
class Word:
    text: str
    start: float  # seconds
    end: float


_ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,Arial Black,{size},&H00FFFFFF,&H0000D7FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,2,60,60,{margin_v},1
Style: Standard,Arial Black,{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _timestamp(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _escape(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\n", " ")


def _group_words(words: list[Word], max_words: int, max_gap: float = 0.8) -> list[list[Word]]:
    groups: list[list[Word]] = []
    current: list[Word] = []
    for word in words:
        if current and (len(current) >= max_words or word.start - current[-1].end > max_gap):
            groups.append(current)
            current = []
        current.append(word)
    if current:
        groups.append(current)
    return groups


def build_ass(
    words: list[Word],
    out_path: Path,
    *,
    style: str = "karaoke",
    words_per_line: int = 4,
    font_size: int = 96,
    margin_v: int = 640,
) -> Path:
    """Write an .ass file from word timestamps.

    style="karaoke": words highlight as spoken (\\k tags).
    style="standard": plain line-by-line captions.
    """
    if style not in ("karaoke", "standard"):
        raise ValueError(f"unknown caption style {style!r}")
    if not words:
        raise ValueError("no words to caption")

    lines = [_ASS_HEADER.format(size=font_size, margin_v=margin_v)]
    for group in _group_words(words, words_per_line):
        start, end = group[0].start, group[-1].end
        if style == "karaoke":
            parts = []
            cursor = group[0].start
            for w in group:
                # \k units are centiseconds; include inter-word gap in the lead word
                duration_cs = max(1, round((w.end - cursor) * 100))
                parts.append(f"{{\\k{duration_cs}}}{_escape(w.text)}")
                cursor = w.end
            text = " ".join(parts)
            style_name = "Karaoke"
        else:
            text = _escape(" ".join(w.text for w in group))
            style_name = "Standard"
        lines.append(
            f"Dialogue: 0,{_timestamp(start)},{_timestamp(end)},{style_name},,0,0,0,,{text}\n"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(lines), encoding="utf-8")
    return out_path


def _subtitles_filter_path(path: Path) -> str:
    """ffmpeg subtitles filter needs escaping on Windows paths (C\\:/...)."""
    posix = path.resolve().as_posix()
    return posix.replace(":", "\\:")


def burn_captions(video: Path, ass_file: Path, dst: Path,
                  on_progress: ProgressCallback | None = None) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        ["-i", str(video), "-vf", f"subtitles='{_subtitles_filter_path(ass_file)}'",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy",
         str(dst)],
        expected_duration=_safe_duration(video), on_progress=on_progress,
    )
    return dst
