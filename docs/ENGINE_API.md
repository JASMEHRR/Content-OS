# Engine API — core API version 1.0

Engines are self-contained packages under `engines/<name>/`. Two rules are
lint-enforced by `tests/test_isolation.py`:

1. Engine code imports **only `core.api`** from the platform.
2. Engines never import each other.

Publishing is unreachable from engine code: connectors can only be imported
by `core/publish/gate.py`, and the gate only publishes items a human approved
in the dashboard. Engines hand finished content to
`ctx.submit_for_approval(...)` and stop.

The **demo engine** (`engines/demo/engine.py`) is the living, tested example
of everything below.

## Package layout

```
engines/<name>/
├─ engine.toml        manifest (required)
├─ __init__.py
├─ engine.py          the Engine class
├─ panel.html         optional Jinja fragment shown on the engine's page
├─ publish_rules.toml optional compliance rules (see below)
└─ README.md          what it does, params, requirements
```

Scaffold all of it: `contentos new-engine <name>` (or `run.bat cli` → same venv).

## Manifest — engine.toml

```toml
[engine]
name = "demo"                     # unique, matches the folder name
version = "0.1.0"
core_api = "1.0"                  # must equal core.CORE_API_VERSION to load
module = "engines.demo.engine"
class = "DemoEngine"
```

Incompatible or malformed manifests surface as a broken-engine card on the
dashboard instead of crashing the platform.

## The Engine class

```python
from core.api import Engine, JobContext

class DemoEngine(Engine):
    name = "demo"
    version = "0.1.0"

    def run(self, ctx: JobContext) -> None:
        """One production run. Executed AS a render-queue job, so per-engine
        quotas apply automatically. Raise on failure - the job records it."""

    def smoke_test(self, ctx: JobContext) -> None:
        """Fast OFFLINE self-check: no network, no credentials, no publishing.
        Raise on failure. The compatibility matrix runs this for every
        installed engine whenever core changes."""
```

## JobContext

| Member | Description |
|---|---|
| `engine_name` | manifest name |
| `work_dir` | isolated folder under the data dir (`X:\ContentOS-Data\jobs\<name>`) |
| `logger` | namespaced, secret-scrubbed logger |
| `params` | dict of run parameters (from UI/API/CLI) |
| `kv` | engine-scoped persistent JSON store: `.get/.set/.delete` |
| `submit_job(kind, payload, priority=50)` | queue a sub-job under this engine |
| `job_status(job_id)` | `{id, status, progress, error, result}` |
| `report_progress(fraction)` | progress of the current run job (0..1) |
| `submit_for_approval(title, media_path, channel_id=, creator_id=, description=, thumbnail_path=, metadata=)` | hand finished content to the approval queue; returns approval id |

Creator-bound content: pass `creator_id` (resolve with
`get_creator_by_handle(handle)`). If that creator's permission status is
`none`, the item lands **blocked** with a visible reason and cannot be
approved until permission is recorded in Settings.

## Services importable from core.api

```python
from core.api import (
    # media (ffmpeg)
    probe, trim, reframe_9_16, extract_thumbnail, mux_narration,
    run_ffmpeg, FFmpegError,
    # captions
    build_ass, burn_captions, Word,        # style="karaoke" | "standard"
    # transcription (faster-whisper, word timestamps)
    transcribe_words,
    # TTS
    get_tts_provider, TTSError,            # "edge" now, "kokoro" slot
    # LLM ladder (Groq→Gemini→Ollama, fails with LLMUnavailable if none configured)
    llm_complete, LLMError, LLMUnavailable,
    # publishing-side lookups (read-only)
    get_channel_by_name, get_creator_by_handle,
)
```

`llm_complete` raising `LLMUnavailable` is the engine's decision point:
optional LLM steps catch it and skip; mandatory ones let it fail the run.

## Compliance rules (optional)

`engines/<name>/publish_rules.toml` is evaluated inside the publish gate,
after human approval:

```toml
[rules]
banned_terms = ["example"]
max_title_length = 100
llm_check = false        # true => LLM pass; fails closed with no provider
```

## Versioning contract

- Additions to core.api are backward compatible within core API 1.0.
- Breaking changes bump `CORE_API_VERSION`; engines declaring the old version
  stop loading (visible on the dashboard) instead of failing at runtime.
- `core/CHANGELOG.md` records every surface change; the compat matrix
  (`pytest tests/test_compat_matrix.py`) is the enforcement.
