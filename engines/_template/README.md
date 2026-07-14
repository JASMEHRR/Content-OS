# __NAME__

Scaffolded Content OS engine. What it does, what it needs, how to run it:

- Run: dashboard → __NAME__ → Run now, or `POST /api/v1/engines/__NAME__/run`.
- Config: this folder owns all engine-private config; core services come from
  `core.api` only.
- State: use `ctx.kv` for persistent engine state.
- Output: `ctx.submit_for_approval(...)` — publishing only ever happens through
  the human approval queue.
