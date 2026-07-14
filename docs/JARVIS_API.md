# Jarvis control API — /api/v1

REST namespace for Ascend's Jarvis client. Localhost only
(`http://127.0.0.1:8317`). Every route requires
`Authorization: Bearer <CONTENTOS_API_TOKEN>` (token in `.env`,
auto-generated on first run, manageable via Settings). 401 otherwise.

**Design boundary:** this API has NO approve, reject, or publish capability,
and never will (test-enforced: `test_no_publish_capability_in_api_v1`).
Approval happens only in the dashboard UI with visual previews.

Formats below are stable from Phase 1; count/list payloads populate as later
phases land. Each entry is written so an Ascend tool declaration can be
copied straight from it.

## Endpoints

### GET /api/v1/status — global platform summary
```json
{"platform": "contentos", "version": "0.1.0", "core_api_version": "1.0",
 "engines": {"total": 0, "enabled": 0, "running": 0},
 "render_queue": {"pending": 0, "running": 0},
 "approvals": {"pending": 0, "blocked": 0}}
```

### GET /api/v1/engines — all engines with state
```json
[{"name": "demo", "version": "0.1.0", "core_api": "1.0", "compatible": true,
  "error": null, "enabled": true, "status": "idle", "last_run_at": null}]
```

### GET /api/v1/engines/{name} — one engine (404 if unknown)

### POST /api/v1/engines/{name}/run — queue an engine run
```json
{"engine": "demo", "status": "queued", "job_id": 42}
```
404 for unknown or disabled engines. The run executes on the render queue;
poll `GET /queue` or `GET /engines/{name}` for progress.

### POST /api/v1/engines/{name}/stop — request an engine stop

### GET /api/v1/queue — render queue status
```json
{"summary": {"pending": 0, "running": 0, "done": 0, "failed": 0, "cancelled": 0},
 "pending": [{"id": 1, "engine": "demo", "kind": "engine_run", "priority": 50,
              "status": "pending", "progress": 0.0, "error": null}],
 "running": [], "failed": []}
```

### GET /api/v1/approvals — approval queue counts + item summaries (read-only)
```json
{"pending": 0, "blocked": 0, "items": []}
```

### GET /api/v1/schedule — today's posting schedule *(arrives Phase 3)*
