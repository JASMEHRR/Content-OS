"""Jarvis-ready control API: /api/v1, bearer-token auth on every route.

DESIGN BOUNDARY (see docs/JARVIS_API.md): this namespace exposes status and
run control ONLY. No endpoint here may approve, reject, or publish content -
approval happens exclusively in the dashboard UI with visual previews.
"""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, HTTPException, Request

from core import CORE_API_VERSION, CORE_VERSION
from core.queue import list_jobs, queue_summary
from core.registry import engine_summaries
from core.secrets.store import get_secret
from core.store import set_engine_state


def require_token(request: Request) -> None:
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    supplied = header.removeprefix("Bearer ").strip()
    expected = get_secret("CONTENTOS_API_TOKEN") or ""
    if not expected or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="invalid token")


router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_token)])


@router.get("/status")
def status() -> dict:
    engines = engine_summaries()
    return {
        "platform": "contentos",
        "version": CORE_VERSION,
        "core_api_version": CORE_API_VERSION,
        "engines": {
            "total": len(engines),
            "enabled": sum(1 for e in engines if e["enabled"]),
            "running": sum(1 for e in engines if e["status"] == "running"),
        },
        "render_queue": {
            "pending": queue_summary()["pending"],
            "running": queue_summary()["running"],
        },
        # Populated in Phase 3; shape is stable for Jarvis from day one.
        "approvals": {"pending": 0, "blocked": 0},
    }


@router.get("/engines")
def engines() -> list[dict]:
    return engine_summaries()


@router.get("/engines/{name}")
def engine_detail(name: str) -> dict:
    for e in engine_summaries():
        if e["name"] == name:
            return e
    raise HTTPException(status_code=404, detail=f"no engine named {name!r}")


@router.post("/engines/{name}/run")
def engine_run(name: str) -> dict:
    """Request an engine run. Phase 1: records the request; the runner
    arrives with the render queue in Phase 2."""
    names = {e["name"] for e in engine_summaries()}
    if name not in names:
        raise HTTPException(status_code=404, detail=f"no engine named {name!r}")
    set_engine_state(name, status="run_requested")
    return {"engine": name, "status": "run_requested"}


@router.post("/engines/{name}/stop")
def engine_stop(name: str) -> dict:
    names = {e["name"] for e in engine_summaries()}
    if name not in names:
        raise HTTPException(status_code=404, detail=f"no engine named {name!r}")
    set_engine_state(name, status="stop_requested")
    return {"engine": name, "status": "stop_requested"}


def _job_brief(job) -> dict:
    return {"id": job.id, "engine": job.engine, "kind": job.kind,
            "priority": job.priority, "status": job.status,
            "progress": job.progress, "error": job.error}


@router.get("/queue")
def queue() -> dict:
    return {
        "summary": queue_summary(),
        "pending": [_job_brief(j) for j in list_jobs(status="pending", limit=50)],
        "running": [_job_brief(j) for j in list_jobs(status="running", limit=10)],
        "failed": [_job_brief(j) for j in list_jobs(status="failed", limit=10)],
    }


@router.get("/approvals")
def approvals() -> dict:
    """Approval queue counts + summaries (read-only; no approve/reject here)."""
    return {"pending": 0, "blocked": 0, "items": []}
