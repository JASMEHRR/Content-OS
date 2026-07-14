# DECISIONS.md — choices made in auto mode

- **D1 (2026-07-14, Phase 1):** Dependencies are installed per-phase rather
  than all upfront (plan listed the full set). Keeps early sessions fast;
  heavy media deps (faster-whisper ~1GB) land with Phase 2 where they're used.
- **D2 (2026-07-14, Phase 1):** `contentos new-engine` CLI command deferred to
  Phase 4 alongside `engines/_template/` (the plan listed it under both
  Phase 1 CLI and Phase 4; it's meaningless without the template).
- **D3 (2026-07-14, Phase 1):** UI routes carry no login (single user,
  localhost bind) but a CSRF origin-guard middleware rejects state-changing
  POSTs from foreign web origins, since any browser page can reach localhost.
  `/api/v1` uses bearer auth instead and is exempt from the origin guard.
- **D4 (2026-07-14, Phase 1):** Secret classification rule: every `.env` key
  is a secret unless it starts with `CONTENTOS_` (platform config), except
  `CONTENTOS_API_TOKEN` which is always a secret. Simple, no registry to
  maintain, scrubber derives from it.
