"""Phase 2 stop-point check: full local render pipeline as one core test.

video + text -> Edge-TTS narration (real network) -> whisper word timestamps
(downloads the small model on first run) -> karaoke captions -> 9:16 reframe
-> muxed, captioned vertical clip.

Marked `integration`: excluded from the default fast suite (network + model
download). Run with:  pytest -m integration -q
"""

import pytest

from core.media import build_ass, burn_captions, mux_narration, probe, reframe_9_16
from core.media.ffmpeg import duration_of, run_ffmpeg
from core.transcribe import transcribe_words
from core.tts import get_tts_provider

pytestmark = pytest.mark.integration

SCRIPT = "Content OS is alive. This clip was rendered end to end by the core pipeline."


def test_full_local_render(tmp_path):
    # Deliberately NOT tmp_platform: whisper's ~500MB model must cache in the
    # real data dir (X:\ContentOS-Data\models) and survive across runs.
    # 1. source video (stand-in for engine-provided footage)
    source = tmp_path / "source.mp4"
    run_ffmpeg(
        ["-f", "lavfi", "-i", "testsrc=duration=8:size=640x360:rate=24",
         "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "8",
         "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", str(source)]
    )

    # 2. TTS narration (real Edge-TTS call)
    narration = get_tts_provider("edge").synthesize(
        SCRIPT, "en-US-ChristopherNeural", tmp_path / "narration.mp3"
    )
    assert duration_of(narration) > 2

    # 3. word timestamps (real faster-whisper, small/int8)
    words = transcribe_words(narration)
    assert len(words) >= 8, f"whisper found too few words: {[w.text for w in words]}"

    # 4. karaoke captions
    ass = build_ass(words, tmp_path / "captions.ass", style="karaoke")

    # 5. narration onto video, reframe to 9:16, burn captions
    with_audio = mux_narration(source, narration, tmp_path / "narrated.mp4")
    vertical = reframe_9_16(with_audio, tmp_path / "vertical.mp4", height=1280)
    final = burn_captions(vertical, ass, tmp_path / "final.mp4")

    stream = next(s for s in probe(final)["streams"] if s["codec_type"] == "video")
    assert stream["height"] == 1280
    assert abs(stream["width"] / stream["height"] - 9 / 16) < 0.02
    assert duration_of(final) > 4
