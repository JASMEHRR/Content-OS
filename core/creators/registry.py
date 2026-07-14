"""Creator registry: per-creator handle + permission status + notes.

Consumed by the publish gate: content bound to a creator whose
permission_status is "none" is BLOCKED from publishing. The future
creator-clips engine (adopted ClipForge) reads this registry; clip-jobs
writes entries from campaign cards.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from core.store.db import get_db_engine

PERMISSION_STATUSES = ("official", "written", "none")

_COLS = "id, handle, platform, permission_status, notes, created_at, updated_at"


def _row(row) -> dict:
    return {
        "id": row[0], "handle": row[1], "platform": row[2],
        "permission_status": row[3], "notes": row[4],
        "created_at": row[5], "updated_at": row[6],
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def add_creator(handle: str, platform: str = "", permission_status: str = "none",
                notes: str = "") -> int:
    handle = handle.strip().lstrip("@")
    if not handle:
        raise ValueError("creator handle is required")
    if permission_status not in PERMISSION_STATUSES:
        raise ValueError(f"permission_status must be one of {PERMISSION_STATUSES}")
    now = _now()
    try:
        with get_db_engine().begin() as conn:
            result = conn.execute(
                text(
                    "INSERT INTO creators (handle, platform, permission_status, notes, "
                    "created_at, updated_at) VALUES (:h, :p, :s, :n, :c, :c)"
                ),
                {"h": handle, "p": platform, "s": permission_status, "n": notes, "c": now},
            )
            return result.lastrowid
    except IntegrityError as exc:
        raise ValueError(f"creator @{handle} already exists") from exc


def get_creator(creator_id: int) -> dict | None:
    with get_db_engine().connect() as conn:
        row = conn.execute(
            text(f"SELECT {_COLS} FROM creators WHERE id = :i"), {"i": creator_id}
        ).fetchone()
    return _row(row) if row else None


def get_creator_by_handle(handle: str) -> dict | None:
    with get_db_engine().connect() as conn:
        row = conn.execute(
            text(f"SELECT {_COLS} FROM creators WHERE handle = :h"),
            {"h": handle.strip().lstrip("@")},
        ).fetchone()
    return _row(row) if row else None


def list_creators() -> list[dict]:
    with get_db_engine().connect() as conn:
        rows = conn.execute(text(f"SELECT {_COLS} FROM creators ORDER BY handle")).fetchall()
    return [_row(r) for r in rows]


def update_creator(creator_id: int, *, permission_status: str | None = None,
                   notes: str | None = None, platform: str | None = None) -> None:
    if permission_status is not None and permission_status not in PERMISSION_STATUSES:
        raise ValueError(f"permission_status must be one of {PERMISSION_STATUSES}")
    sets, params = ["updated_at = :u"], {"i": creator_id, "u": _now()}
    if permission_status is not None:
        sets.append("permission_status = :s")
        params["s"] = permission_status
    if notes is not None:
        sets.append("notes = :n")
        params["n"] = notes
    if platform is not None:
        sets.append("platform = :p")
        params["p"] = platform
    with get_db_engine().begin() as conn:
        conn.execute(text(f"UPDATE creators SET {', '.join(sets)} WHERE id = :i"), params)
