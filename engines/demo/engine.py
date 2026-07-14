"""demo engine — the platform's living proof and the ENGINE_API.md example.

Pipeline: local video + script text → Edge-TTS narration → whisper word
timestamps → karaoke captions → 9:16 reframe → thumbnail → approval queue.
On dashboard approval it publishes as a PRIVATE upload via the core YouTube
connector (staged automatically until the channel is credentialed).

Run params (all optional):
  video:   path to a source video (default: generates a test pattern)
  script:  path to a text file to narrate (default: engines/demo/sample_script.txt)
  channel: channel name to bind (default: config below)
"""

from __future__ import annotations

from pathlib import Path

from core.api import (
    Engine,
    JobContext,
    build_ass,
    burn_captions,
    extract_thumbnail,
    get_channel_by_name,
    get_tts_provider,
    mux_narration,
    reframe_9_16,
    run_ffmpeg,
    transcribe_words,
)

DEFAULT_CHANNEL = "test-youtube"
VOICE = "en-US-ChristopherNeural"
SAMPLE_SCRIPT = Path(__file__).parent / "sample_script.txt"


class DemoEngine(Engine):
    name = "demo"
    version = "0.1.0"

    def _source_video(self, ctx: JobContext) -> Path:
        if ctx.params.get("video"):
            src = Path(ctx.params["video"])
            if not src.exists():
                raise FileNotFoundError(f"video param does not exist: {src}")
            return src
        generated = ctx.work_dir / "generated_source.mp4"
        run_ffmpeg(
            ["-f", "lavfi", "-i", "testsrc2=duration=12:size=1280x720:rate=24",
             "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "12",
             "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", str(generated)]
        )
        return generated

    def _script_text(self, ctx: JobContext) -> str:
        script_path = Path(ctx.params.get("script") or SAMPLE_SCRIPT)
        if not script_path.exists():
            raise FileNotFoundError(f"script file does not exist: {script_path}")
        text = script_path.read_text(encoding="utf-8").strip()
        if not text:
            raise ValueError(f"script file is empty: {script_path}")
        return text

    def run(self, ctx: JobContext) -> None:
        run_number = ctx.kv.get("runs", 0) + 1
        out = ctx.work_dir / f"run_{run_number}"
        out.mkdir(parents=True, exist_ok=True)

        source = self._source_video(ctx)
        script = self._script_text(ctx)
        ctx.report_progress(0.1)

        narration = get_tts_provider("edge").synthesize(script, VOICE, out / "narration.mp3")
        ctx.report_progress(0.3)

        words = transcribe_words(narration)
        if not words:
            raise RuntimeError("transcription produced no words — cannot caption")
        ass = build_ass(words, out / "captions.ass", style="karaoke")
        ctx.report_progress(0.5)

        narrated = mux_narration(source, narration, out / "narrated.mp4")
        vertical = reframe_9_16(narrated, out / "vertical.mp4", height=1920)
        final = burn_captions(vertical, ass, out / "final.mp4")
        thumb = extract_thumbnail(final, out / "thumb.jpg", at_seconds=1.0)
        ctx.report_progress(0.9)

        channel_name = ctx.params.get("channel", DEFAULT_CHANNEL)
        channel = get_channel_by_name(channel_name)
        approval_id = ctx.submit_for_approval(
            title=f"Content OS demo run {run_number}",
            media_path=final,
            channel_id=channel["id"] if channel else None,
            description="Rendered end-to-end by the Content OS demo engine. "
                        "Private upload only.",
            thumbnail_path=thumb,
            metadata={"script_chars": len(script), "words": len(words)},
        )
        ctx.kv.set("runs", run_number)
        ctx.logger.info(
            "demo run %d complete → approval item %d (channel: %s)",
            run_number, approval_id, channel_name if channel else "UNBOUND",
        )

    def smoke_test(self, ctx: JobContext) -> None:
        """Offline: exercises captions + render + approval submission with a
        tiny generated clip. No TTS, no whisper, no credentials."""
        from core.api import Word

        out = ctx.work_dir / "smoke"
        out.mkdir(parents=True, exist_ok=True)
        clip = out / "clip.mp4"
        run_ffmpeg(
            ["-f", "lavfi", "-i", "testsrc=duration=1:size=320x240:rate=10",
             "-c:v", "libx264", "-preset", "veryfast", str(clip)]
        )
        words = [Word("smoke", 0.0, 0.4), Word("test", 0.5, 0.9)]
        ass = build_ass(words, out / "smoke.ass", style="karaoke")
        final = burn_captions(clip, ass, out / "smoke_final.mp4")
        assert final.exists() and final.stat().st_size > 0

        approval_id = ctx.submit_for_approval(
            title="demo smoke test item", media_path=final,
            metadata={"smoke": True},
        )
        assert approval_id > 0
