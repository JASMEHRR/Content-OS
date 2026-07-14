# core changelog

## 0.1.0 — core API 1.0 (Phase 1)
- Initial API surface: `Engine`, `JobContext` (work_dir, logger, kv),
  `make_job_context`, `CORE_API_VERSION`.
- Store: SQLite + migration runner, engine state, engine-scoped KV.
- Secrets: .env-backed store, masking, log scrubbing, API token autogen.
- Registry: engine.toml discovery, safe loading, summaries.
