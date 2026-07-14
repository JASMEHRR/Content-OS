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
- **D5 (2026-07-14, Phase 2):** LLM providers call REST APIs directly via
  httpx instead of installing the groq/google-genai SDKs the plan listed.
  Two fewer dependencies; the ladder interface hides the difference. Swap to
  SDKs later only if streaming/tool-use is needed.
- **D6 (2026-07-14, Phase 2):** Engine runs execute AS queue jobs (design
  settled ahead of Phase 4): the worker's per-engine quota then naturally
  prevents one engine from starving others. Media calls inside a run happen
  inline within that job's slot. Sub-jobs remain possible via
  JobContext.submit_job.
- **D7 (2026-07-14, Phase 2):** Whisper/device knobs are env config
  (CONTENTOS_WHISPER_MODEL/_DEVICE, defaults small/cpu-int8), not Settings
  UI — they change rarely and only when hardware changes.
- **D8 (2026-07-14, Phase 3):** No apscheduler: the posting scheduler is a
  30s-poll publisher thread (same pattern as the queue worker). Calendars
  compute jittered slots deterministically (sha256 of channel/date/slot) +
  channel_id seconds so channels can never share an identical moment.
- **D9 (2026-07-14, Phase 3):** The security-review skill can't run in this
  repo (it hard-requires an origin remote; this repo never pushes by design).
  Equivalent review done inline each security-relevant phase and noted in
  PROGRESS.md; re-evaluate if the repo ever gains a remote.
- **D11 (2026-07-14, Phase 5):** contentrewards.com renders campaign data as
  Next.js RSC flight payloads (escaped JSON in script chunks), not plain DOM.
  Parser reads the RSC payload first (467 live campaigns extracted) with the
  DOM heuristic and clearly-marked mock data as fallbacks. Rate is parsed
  from titles when present; the site exposes no structured rate field.
- **D12 (2026-07-14, Phase 5):** Engine panels: optional panel.py with
  get_panel_context()/handle_action(form) rendered/dispatched by the shell —
  engines contribute UI without touching FastAPI. Campaign→creator one-click
  uses core.api.add_creator with permission 'none' (stays publish-blocked).
- **D10 (2026-07-14, Phase 3):** YouTube quota: uploads_per_day is enforced
  in the connector via a KV daily counter (default 6/day per channel,
  config-overridable); the 2026 API bucket is ~100/day so ours is a posting
  policy, not a hard API ceiling. Unit-pool tracking deferred until
  non-upload calls exist (analytics phase).
