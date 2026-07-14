# Content OS — build progress

## Phase status
- [x] **Phase 1 — Skeleton & spine** (2026-07-14): repo, git, venv (py 3.12),
  config system, SQLite store + migration runner + engine-scoped KV, secrets
  store with log scrubbing, dashboard shell (Home/Settings) with CSRF origin
  guard, `/api/v1` with bearer auth (status/engines/run/stop/queue/approvals),
  CLI (`serve`, `cli`, `version`), run.bat, isolation lints, 19 tests green +
  1 expected skip (compat matrix — no engines yet). Live-verified: UI 200,
  API 401 without token / 200 with.
- [x] **Phase 2 — Media core** (2026-07-14): render queue (priorities,
  per-engine quota fairness, worker thread in dashboard lifespan, orphan
  recovery, progress), ffmpeg utils (trim/9:16 reframe/thumbnails/narration
  mux with progress callbacks), ASS captions (karaoke \k + standard) +
  burn-in, faster-whisper (small/int8/CPU, model cached at
  X:\ContentOS-Data\models\whisper), Edge-TTS + Kokoro slot, LLM ladder
  (Groq→Gemini→Ollama via httpx, graceful no-key degradation). core.api
  re-exports all services; JobContext gained submit_job/job_status/
  report_progress. 44 fast tests + integration render (video+text → TTS →
  captions → 9:16 vertical clip) PASSED against real Edge-TTS and whisper.
- [x] **Phase 3 — Publishing & gating** (2026-07-14): channels/creators/
  approvals/uploads schema, YouTube connector (real upload path, privacy
  FORCED private, per-channel GCP project + config quota buckets, OAuth
  helper), Instagram (resumable upload, staged) + Pinterest (v5 video pins,
  staged) + TikTok stub, posting calendars with deterministic jitter +
  per-channel uniqueness guarantee, approval queue (pending/approved/
  rejected/blocked with visible reasons), gate.py chokepoint (only connector
  importer, lint-enforced; re-checks creator permission + compliance after
  approval), publisher loop, compliance rules (banned terms, title length,
  LLM pass that fails closed), approvals UI with keyboard shortcuts +
  autoplay previews, Settings channels/creators sections, /api/v1 approvals
  + schedule real. Code-review (6 findings fixed: approve() scheduling race,
  IG memory streaming, OAuth error feedback, WAL mode, jitter guarantee,
  double queries) + inline security review (added .env value injection
  guard; skill itself needs origin/HEAD which this local-only repo lacks).
  68 tests green.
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
3. Next up: Phase 4 — engine system + demo engine (freeze core.api 1.0,
   engines/_template/, `contentos new-engine`, demo engine E2E through the
   real queue + approval + private YouTube upload, ENGINE_API.md from demo).
   No new deps expected.
4. Slow-path check when touching media/TTS/whisper:
   `pytest -m integration -q` (needs network; model already cached on X:).

## Needs Jasmehr (running list — final report will consolidate)
- Google Cloud project + OAuth client for the test YouTube channel (needed
  by Phase 3/4; step-by-step in the approved plan).
- Meta app + review, Pinterest trial app (staged mode covers until granted).
- Reddit script app (only for future rezclips adoption).
- LLM keys (GROQ_API_KEY / GEMINI_API_KEY) via Settings UI, whenever.
