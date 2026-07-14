# Content OS — build progress

## Phase status
- [x] **Phase 1 — Skeleton & spine** (2026-07-14): repo, git, venv (py 3.12),
  config system, SQLite store + migration runner + engine-scoped KV, secrets
  store with log scrubbing, dashboard shell (Home/Settings) with CSRF origin
  guard, `/api/v1` with bearer auth (status/engines/run/stop/queue/approvals),
  CLI (`serve`, `cli`, `version`), run.bat, isolation lints, 19 tests green +
  1 expected skip (compat matrix — no engines yet). Live-verified: UI 200,
  API 401 without token / 200 with.
- [ ] **Phase 2 — Media core**: render queue, ffmpeg utils (trim/reframe/
  thumbnails), ASS captions (karaoke + standard), faster-whisper, TTS
  (Edge-TTS + Kokoro slot), LLM ladder (Groq→Gemini→Ollama).
- [ ] **Phase 3 — Publishing & gating**: YouTube/Instagram/Pinterest
  connectors (staged mode), calendars + jitter, approval queue + gate,
  creator registry + permission blocking, compliance hook.
- [ ] **Phase 4 — Engine system + demo**: `_template/`, `contentos new-engine`,
  compat matrix live, demo engine E2E (render → approval → private upload),
  ENGINE_API.md.
- [ ] **Phase 5 — clip-jobs + polish + handoff**: contentrewards source,
  campaign inbox, approval-queue UX (shortcuts/autoplay), JARVIS_API.md
  complete, ENGINE_ADOPTION.md final, HANDOFF.md, final report.

## Resume instructions for the next session
1. Read this file, DECISIONS.md, and CLAUDE.md.
2. `run.bat` should boot the dashboard; `.venv\Scripts\python.exe -m pytest -q`
   should be green before starting new work.
3. Next up: Phase 2 (see the approved plan for scope). New deps to install
   then: apscheduler, edge-tts, faster-whisper (see DECISIONS.md D2).

## Needs Jasmehr (running list — final report will consolidate)
- Google Cloud project + OAuth client for the test YouTube channel (needed
  by Phase 3/4; step-by-step in the approved plan).
- Meta app + review, Pinterest trial app (staged mode covers until granted).
- Reddit script app (only for future rezclips adoption).
- LLM keys (GROQ_API_KEY / GEMINI_API_KEY) via Settings UI, whenever.
