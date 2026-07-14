"""Engine runner: executes engine runs as queue jobs.

The "engine_run" job kind is registered at dashboard startup. Submitting one
(UI Run button, /api/v1/engines/{name}/run, or CLI) queues the engine's run;
the worker's per-engine quota then guarantees one engine can't starve others.
"""

from __future__ import annotations

import logging

from core.api import make_job_context
from core.queue import register_handler, submit_job
from core.queue.jobs import Job
from core.registry import discover_engines, load_engine
from core.store import get_engine_state, set_engine_state

log = logging.getLogger("core.runner")

ENGINE_RUN_KIND = "engine_run"


def request_engine_run(name: str, params: dict | None = None, priority: int = 50) -> int:
    """Queue a run for an engine. Raises ValueError for unknown/disabled engines."""
    manifests = {m.name: m for m in discover_engines()}
    if name not in manifests:
        raise ValueError(f"no engine named {name!r}")
    state = get_engine_state(name)
    if not state["enabled"]:
        raise ValueError(f"engine {name!r} is disabled")
    job_id = submit_job(name, ENGINE_RUN_KIND, {"params": params or {}}, priority)
    set_engine_state(name, status="queued")
    return job_id


def _run_engine_job(job: Job) -> dict:
    manifests = {m.name: m for m in discover_engines()}
    manifest = manifests.get(job.engine)
    if manifest is None:
        raise RuntimeError(f"engine {job.engine!r} not found on disk")
    engine = load_engine(manifest)
    ctx = make_job_context(job.engine)
    ctx.current_job_id = job.id
    ctx.params = job.payload.get("params", {})
    set_engine_state(job.engine, status="running")
    try:
        engine.run(ctx)
    except Exception:
        set_engine_state(job.engine, status="failed", touch_last_run=True)
        raise
    set_engine_state(job.engine, status="idle", touch_last_run=True)
    return {"engine": job.engine}


def register_engine_runner() -> None:
    register_handler(ENGINE_RUN_KIND, _run_engine_job)
