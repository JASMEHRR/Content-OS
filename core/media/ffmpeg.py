"""ffmpeg/ffprobe wrappers.

Every subprocess call has explicit error handling: nonzero exit raises
FFmpegError carrying the tail of stderr. Progress callbacks parse ffmpeg's
-progress output so the render queue can report percent complete.
"""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path
from typing import Callable

log = logging.getLogger("core.media")

ProgressCallback = Callable[[float], None]


class FFmpegError(RuntimeError):
    pass


def _run(cmd: list[str], timeout: int = 1800) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace",
        )
    except FileNotFoundError as exc:
        raise FFmpegError(f"{cmd[0]} not found on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise FFmpegError(f"{cmd[0]} timed out after {timeout}s") from exc


def probe(path: Path) -> dict:
    """ffprobe stream/format info. Raises FFmpegError on failure."""
    proc = _run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(path)],
        timeout=60,
    )
    if proc.returncode != 0:
        raise FFmpegError(f"ffprobe failed for {path}: {proc.stderr[-500:]}")
    return json.loads(proc.stdout)


def duration_of(path: Path) -> float:
    info = probe(path)
    try:
        return float(info["format"]["duration"])
    except (KeyError, ValueError) as exc:
        raise FFmpegError(f"no duration in probe of {path}") from exc


def run_ffmpeg(
    args: list[str],
    *,
    expected_duration: float | None = None,
    on_progress: ProgressCallback | None = None,
    timeout: int = 1800,
) -> None:
    """Run ffmpeg with -y; stream -progress output for percent callbacks."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-progress", "pipe:1", "-nostats", *args]
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
        )
    except FileNotFoundError as exc:
        raise FFmpegError("ffmpeg not found on PATH") from exc

    assert proc.stdout is not None
    try:
        for line in proc.stdout:
            if on_progress and expected_duration and line.startswith("out_time_ms="):
                try:
                    out_seconds = int(line.split("=", 1)[1]) / 1_000_000
                    on_progress(min(out_seconds / expected_duration, 0.99))
                except ValueError:
                    pass
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        raise FFmpegError(f"ffmpeg timed out after {timeout}s") from exc
    if proc.returncode != 0:
        stderr = proc.stderr.read() if proc.stderr else ""
        raise FFmpegError(f"ffmpeg failed ({proc.returncode}): {stderr[-800:]}")
    if on_progress:
        on_progress(1.0)


def trim(src: Path, dst: Path, start: float, end: float,
         on_progress: ProgressCallback | None = None) -> Path:
    """Re-encoding trim (frame-accurate; stream copy would snap to keyframes)."""
    if end <= start:
        raise ValueError(f"trim end ({end}) must be after start ({start})")
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        ["-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(src),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac",
         str(dst)],
        expected_duration=end - start, on_progress=on_progress,
    )
    return dst


def reframe_9_16(src: Path, dst: Path, height: int = 1920,
                 on_progress: ProgressCallback | None = None) -> Path:
    """Center-crop reframe to 9:16 (default 1080x1920)."""
    width = round(height * 9 / 16 / 2) * 2
    vf = (
        f"scale='if(gt(a,9/16),-2,{width})':'if(gt(a,9/16),{height},-2)',"
        f"crop={width}:{height}"
    )
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        ["-i", str(src), "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac",
         str(dst)],
        expected_duration=_safe_duration(src), on_progress=on_progress,
    )
    return dst


def extract_thumbnail(src: Path, dst: Path, at_seconds: float = 1.0) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(["-ss", f"{at_seconds:.3f}", "-i", str(src), "-frames:v", "1", str(dst)])
    return dst


def mux_narration(video: Path, narration: Path, dst: Path,
                  keep_original_audio: bool = False,
                  original_audio_volume: float = 0.15,
                  on_progress: ProgressCallback | None = None) -> Path:
    """Add a narration track; video is padded/cut to the longer of the two."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if keep_original_audio:
        filter_arg = (
            f"[0:a]volume={original_audio_volume}[bg];"
            "[bg][1:a]amix=inputs=2:duration=longest[aout]"
        )
        args = ["-i", str(video), "-i", str(narration),
                "-filter_complex", filter_arg, "-map", "0:v", "-map", "[aout]"]
    else:
        args = ["-i", str(video), "-i", str(narration),
                "-map", "0:v", "-map", "1:a"]
    run_ffmpeg(
        [*args, "-c:v", "copy", "-c:a", "aac", "-shortest", str(dst)],
        expected_duration=_safe_duration(video), on_progress=on_progress,
    )
    return dst


def _safe_duration(path: Path) -> float | None:
    try:
        return duration_of(path)
    except FFmpegError:
        return None
