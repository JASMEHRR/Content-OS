# core changelog

## 0.5.0 — core API 1.0 (Phase 5)
- Engine panels: optional panel.py (get_panel_context / handle_action)
  rendered and dispatched by the dashboard shell.
- core.api additions (backward compatible): add_creator.

## 0.4.0 — core API 1.0 (Phase 4)
- Engine runner: engine runs execute as "engine_run" queue jobs; state
  transitions (queued/running/idle/failed) recorded; params via JobContext.
- Scaffolding: engines/_template + `contentos new-engine` + `contentos cli
  <engine> run` (synchronous, no dashboard needed).
- Panels: engines/<name>/panel.html renders inside the engine's dashboard page.
- core.api additions (backward compatible): run_ffmpeg re-export,
  JobContext.params, get_channel_by_name.
- Compatibility matrix is live: demo engine's smoke test runs on every core
  change.

## 0.3.0 — core API 1.0 (Phase 3)
- Publishing: channels, connectors (YouTube real/private-forced, Instagram +
  Pinterest staged, TikTok stub), calendars + jitter, publisher loop.
- Approval queue: submit/approve/reject/block lifecycle; gate.py is the only
  connector importer (lint-enforced) and re-checks creator permission +
  compliance after human approval.
- Creator registry with permission statuses; compliance rules per engine
  (fails closed, optional LLM pass).
- core.api additions (backward compatible): JobContext.submit_for_approval,
  get_creator_by_handle.
- Store: WAL mode enabled.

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
