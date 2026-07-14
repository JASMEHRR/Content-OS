"""Media utility tests against real ffmpeg with tiny generated videos."""

import pytest

from core.media import build_ass, burn_captions, extract_thumbnail, probe, reframe_9_16, trim
from core.media.captions import Word
from core.media.ffmpeg import FFmpegError, duration_of, run_ffmpeg

WORDS = [
    Word("hello", 0.0, 0.4),
    Word("content", 0.5, 1.0),
    Word("os", 1.1, 1.4),
    Word("world", 1.5, 1.9),
    Word("again", 2.5, 2.9),  # >0.8s gap forces a new caption line
]


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory):
    """2-second 320x240 test video with a sine audio track."""
    path = tmp_path_factory.mktemp("media") / "sample.mp4"
    run_ffmpeg(
        ["-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=15",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
         "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-shortest",
         str(path)]
    )
    return path


def _video_stream(path):
    return next(s for s in probe(path)["streams"] if s["codec_type"] == "video")


def test_probe_and_duration(sample_video):
    assert _video_stream(sample_video)["width"] == 320
    assert 1.5 < duration_of(sample_video) < 2.5


def test_trim(sample_video, tmp_path):
    out = trim(sample_video, tmp_path / "cut.mp4", start=0.5, end=1.5)
    assert 0.7 < duration_of(out) < 1.3


def test_trim_validates_range(sample_video, tmp_path):
    with pytest.raises(ValueError):
        trim(sample_video, tmp_path / "bad.mp4", start=1.0, end=0.5)


def test_reframe_9_16(sample_video, tmp_path):
    out = reframe_9_16(sample_video, tmp_path / "vertical.mp4", height=320)
    stream = _video_stream(out)
    assert stream["height"] == 320
    assert abs(stream["width"] / stream["height"] - 9 / 16) < 0.02


def test_thumbnail(sample_video, tmp_path):
    out = extract_thumbnail(sample_video, tmp_path / "thumb.jpg", at_seconds=0.5)
    assert out.exists() and out.stat().st_size > 0


def test_ffmpeg_error_carries_stderr(tmp_path):
    with pytest.raises(FFmpegError, match="ffmpeg failed"):
        run_ffmpeg(["-i", str(tmp_path / "does_not_exist.mp4"), str(tmp_path / "out.mp4")])


def test_build_ass_karaoke(tmp_path):
    out = build_ass(WORDS, tmp_path / "k.ass", style="karaoke", words_per_line=4)
    content = out.read_text(encoding="utf-8")
    assert "\\k" in content
    assert content.count("Dialogue:") == 2  # gap after 4th word starts a new line
    assert "hello" in content and "again" in content


def test_build_ass_standard(tmp_path):
    out = build_ass(WORDS, tmp_path / "s.ass", style="standard")
    content = out.read_text(encoding="utf-8")
    assert "\\k" not in content
    assert "hello content os world" in content


def test_build_ass_rejects_bad_input(tmp_path):
    with pytest.raises(ValueError):
        build_ass([], tmp_path / "x.ass")
    with pytest.raises(ValueError):
        build_ass(WORDS, tmp_path / "x.ass", style="fancy")


def test_burn_captions(sample_video, tmp_path):
    ass = build_ass(WORDS, tmp_path / "c.ass", style="karaoke")
    out = burn_captions(sample_video, ass, tmp_path / "captioned.mp4")
    assert out.exists()
    assert _video_stream(out)["width"] == 320
