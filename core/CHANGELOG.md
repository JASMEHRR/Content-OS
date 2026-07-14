# core changelog

## 0.2.0 — core API 1.0 (Phase 2)
- Render queue: SQLite jobs, priorities, per-engine quota fairness, worker
  thread (started by the dashboard), orphan recovery, progress tracking.
- Media: ffmpeg/ffprobe wrappers (trim, 9:16 reframe, thumbnails, narration
  mux), ASS captions (karaoke word-style + standard), burn-in.
- Transcription: faster-whisper (lazy load, CPU int8 default, model cached
  under the data dir).
- TTS: provider interface, Edge-TTS working, Kokoro slot.
- LLM: httpx-based Groq/Gemini/Ollama behind one ladder with fallback.
- core.api additions (backward compatible): media/transcribe/tts/llm
  re-exports; JobContext.submit_job/job_status/report_progress.

## 0.1.0 — core API 1.0 (Phase 1)
- Initial API surface: `Engine`, `JobContext` (work_dir, logger, kv),
  `make_job_context`, `CORE_API_VERSION`.
- Store: SQLite + migration runner, engine state, engine-scoped KV.
- Secrets: .env-backed store, masking, log scrubbing, API token autogen.
- Registry: engine.toml discovery, safe loading, summaries.
