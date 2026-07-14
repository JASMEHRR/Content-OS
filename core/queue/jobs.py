"""Render queue job records.

Jobs are rows in SQLite; the QueueWorker (worker.py) executes them. Engines
submit jobs through JobContext and never touch this module directly.

Status flow: pending -> running -> done | failed | cancelled
Priority: higher runs first (default 50). Fairness across engines is the
worker's job, not the submitter's.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text

from core.store.db import get_db_engine

ACTIVE_STATUSES = ("pending", "running")


@dataclass
class Job:
    id: int
    engine: str
    kind: str
    priority: int
    status: str
    payload: dict
    progress: float
    error: str | None
    result: dict | None
    created_at: str
    started_at: str | None
    finished_at: str | None


def _row_to_job(row) -> Job:
    return Job(
        id=row[0], engine=row[1], kind=row[2], priority=row[3], status=row[4],
        payload=json.loads(row[5]), progress=row[6], error=row[7],
        result=json.loads(row[8]) if row[8] else None,
        created_at=row[9], started_at=row[10], finished_at=row[11],
    )


_COLS = "id, engine, kind, priority, status, payload, progress, error, result, created_at, started_at, finished_at"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def submit_job(engine: str, kind: str, payload: dict[str, Any], priority: int = 50) -> int:
    with get_db_engine().begin() as conn:
        result = conn.execute(
            text(
                "INSERT INTO jobs (engine, kind, priority, payload, created_at) "
                "VALUES (:e, :k, :p, :pl, :c)"
            ),
            {"e": engine, "k": kind, "p": priority, "pl": json.dumps(payload), "c": _now()},
        )
        return result.lastrowid


def get_job(job_id: int) -> Job | None:
    with get_db_engine().connect() as conn:
        row = conn.execute(
            text(f"SELECT {_COLS} FROM jobs WHERE id = :i"), {"i": job_id}
        ).fetchone()
    return _row_to_job(row) if row else None


def list_jobs(status: str | None = None, limit: int = 100) -> list[Job]:
    query = f"SELECT {_COLS} FROM jobs"
    params: dict = {"l": limit}
    if status:
        query += " WHERE status = :s"
        params["s"] = status
    query += " ORDER BY priority DESC, id LIMIT :l"
    with get_db_engine().connect() as conn:
        rows = conn.execute(text(query), params).fetchall()
    return [_row_to_job(r) for r in rows]


def claim_next_job(running_engines_at_quota: set[str]) -> Job | None:
    """Atomically claim the best pending job whose engine has spare quota."""
    with get_db_engine().begin() as conn:
        rows = conn.execute(
            text(
                f"SELECT {_COLS} FROM jobs WHERE status = 'pending' "
                "ORDER BY priority DESC, id LIMIT 20"
            )
        ).fetchall()
        for row in rows:
            job = _row_to_job(row)
            if job.engine in running_engines_at_quota:
                continue
            updated = conn.execute(
                text(
                    "UPDATE jobs SET status = 'running', started_at = :t "
                    "WHERE id = :i AND status = 'pending'"
                ),
                {"i": job.id, "t": _now()},
            )
            if updated.rowcount == 1:
                job.status = "running"
                return job
    return None


def set_progress(job_id: int, progress: float) -> None:
    with get_db_engine().begin() as conn:
        conn.execute(
            text("UPDATE jobs SET progress = :p WHERE id = :i"),
            {"p": max(0.0, min(1.0, progress)), "i": job_id},
        )


def finish_job(job_id: int, *, result: dict | None = None, error: str | None = None) -> None:
    status = "failed" if error else "done"
    with get_db_engine().begin() as conn:
        conn.execute(
            text(
                "UPDATE jobs SET status = :s, error = :e, result = :r, "
                "progress = :p, finished_at = :t WHERE id = :i"
            ),
            {
                "s": status,
                "e": error,
                "r": json.dumps(result) if result else None,
                "p": 1.0 if not error else 0.0,
                "t": _now(),
                "i": job_id,
            },
        )


def cancel_job(job_id: int) -> bool:
    """Cancel a pending job. Running jobs finish (ffmpeg is not interrupted)."""
    with get_db_engine().begin() as conn:
        updated = conn.execute(
            text(
                "UPDATE jobs SET status = 'cancelled', finished_at = :t "
                "WHERE id = :i AND status = 'pending'"
            ),
            {"i": job_id, "t": _now()},
        )
        return updated.rowcount == 1


def running_count_by_engine() -> dict[str, int]:
    with get_db_engine().connect() as conn:
        rows = conn.execute(
            text("SELECT engine, COUNT(*) FROM jobs WHERE status = 'running' GROUP BY engine")
        ).fetchall()
    return {r[0]: r[1] for r in rows}


def queue_summary() -> dict:
    with get_db_engine().connect() as conn:
        rows = conn.execute(
            text("SELECT status, COUNT(*) FROM jobs GROUP BY status")
        ).fetchall()
    counts = {r[0]: r[1] for r in rows}
    return {
        "pending": counts.get("pending", 0),
        "running": counts.get("running", 0),
        "done": counts.get("done", 0),
        "failed": counts.get("failed", 0),
        "cancelled": counts.get("cancelled", 0),
    }


def recover_orphaned_running_jobs() -> int:
    """On startup: jobs left 'running' by a crash/shutdown go back to pending."""
    with get_db_engine().begin() as conn:
        updated = conn.execute(
            text("UPDATE jobs SET status = 'pending', started_at = NULL WHERE status = 'running'")
        )
        return updated.rowcount
