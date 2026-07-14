# Content OS — orientation for Claude Code sessions

Master platform for automated content engines. Multi-session build; read
PROGRESS.md for where we are and DECISIONS.md for choices already made.
The approved build plan (architecture, phases, questions answered by defaults)
lives at `C:\Users\jasme\.claude\plans\content-os-bubbly-moore.md`.

## Hard rules (never change)
- NEVER `git push`. Local commits only, one per phase.
- NEVER make any upload public. Test uploads are always PRIVATE.
- NEVER write secrets to logs, commits, or console. Secrets live in `.env`
  (gitignored), managed by `core/secrets/` + the Settings UI.
- NOTHING publishes without passing the dashboard approval queue. `/api/v1`
  must never gain approve/reject/publish endpoints (test-enforced).

## Layout
- `core/` — platform internals. Engines may import ONLY `core.api`
  (AST-lint enforced in tests/test_isolation.py).
- `engines/<name>/` — self-contained engine packages with `engine.toml`
  manifests. Never import one engine from another (enforced).
- `dashboard/` — FastAPI + Jinja + vanilla JS (no npm build). Port 8317,
  localhost only. `/api/v1` = bearer-token Jarvis API (status/control only).
- `contentos/` — CLI (`serve`, `cli <engine>`; `new-engine` arrives Phase 4).
- `tests/` — run with `.venv\Scripts\python.exe -m pytest -q`. The compat
  matrix test runs every engine's smoke test; keep it green after core changes.
- Data lives at `X:\ContentOS-Data` (config: `CONTENTOS_DATA_DIR`).

## Workflow
- Launcher: `run.bat` (setup-if-needed → uvicorn → browser).
- Only `core/publish/gate.py` may import publishing connectors (enforced).
- Every phase ends: tests green → PROGRESS.md updated → local commit.
- Adopting external apps (ClipForge, rezclips): follow docs/ENGINE_ADOPTION.md.
