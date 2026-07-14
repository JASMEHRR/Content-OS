"""Approval queue: every engine's finished content lands here; NOTHING
publishes without an item here reaching status 'approved' via the dashboard
UI (the only surface with approve/reject).

Status flow:
  pending -> approved -> publishing -> published | publish_failed
  pending -> rejected
  pending -> blocked (creator permission "none"; auto-derived, visible reason)

Blocking is (re)evaluated on submit and again inside the publish gate, so a
permission change after approval still cannot leak content out.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from core.creators import get_creator
from core.store.db import get_db_engine

_COLS = ("id, engine, title, description, media_path, thumbnail_path, channel_id, "
         "creator_id, status, blocked_reason, publish_after, metadata, created_at, "
         "reviewed_at, published_at")


def _row(row) -> dict:
    return {
        "id": row[0], "engine": row[1], "title": row[2], "description": row[3],
        "media_path": row[4], "thumbnail_path": row[5], "channel_id": row[6],
        "creator_id": row[7], "status": row[8], "blocked_reason": row[9],
        "publish_after": row[10], "metadata": json.loads(row[11]),
        "created_at": row[12], "reviewed_at": row[13], "published_at": row[14],
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def creator_block_reason(creator_id: int | None) -> str | None:
    if creator_id is None:
        return None
    creator = get_creator(creator_id)
    if creator is None:
        return f"creator id {creator_id} not found in registry"
    if creator["permission_status"] == "none":
        return (f"creator @{creator['handle']} has permission status 'none' — "
                "publishing is blocked until permission is recorded")
    return None


def submit_approval(engine: str, title: str, media_path: str | Path,
                    channel_id: int | None = None, creator_id: int | None = None,
                    description: str = "", thumbnail_path: str | Path | None = None,
                    metadata: dict | None = None) -> int:
    media_path = Path(media_path)
    if not media_path.exists():
        raise FileNotFoundError(f"approval media does not exist: {media_path}")
    reason = creator_block_reason(creator_id)
    status = "blocked" if reason else "pending"
    with get_db_engine().begin() as conn:
        result = conn.execute(
            text(
                "INSERT INTO approvals (engine, title, description, media_path, "
                "thumbnail_path, channel_id, creator_id, status, blocked_reason, "
                "metadata, created_at) VALUES (:e, :t, :d, :m, :th, :ch, :cr, :s, "
                ":br, :md, :c)"
            ),
            {
                "e": engine, "t": title, "d": description, "m": str(media_path),
                "th": str(thumbnail_path) if thumbnail_path else None,
                "ch": channel_id, "cr": creator_id, "s": status, "br": reason,
                "md": json.dumps(metadata or {}), "c": _now(),
            },
        )
        return result.lastrowid


def get_approval(approval_id: int) -> dict | None:
    with get_db_engine().connect() as conn:
        row = conn.execute(
            text(f"SELECT {_COLS} FROM approvals WHERE id = :i"), {"i": approval_id}
        ).fetchone()
    return _row(row) if row else None


def list_approvals(status: str | None = None, limit: int = 200) -> list[dict]:
    query = f"SELECT {_COLS} FROM approvals"
    params: dict = {"l": limit}
    if status:
        query += " WHERE status = :s"
        params["s"] = status
    with get_db_engine().connect() as conn:
        rows = conn.execute(text(query + " ORDER BY id LIMIT :l"), params).fetchall()
    return [_row(r) for r in rows]


def _set_status(approval_id: int, from_statuses: tuple[str, ...], to_status: str,
                *, reason: str | None = None, touch: str | None = None) -> bool:
    sets = "status = :to, blocked_reason = :br"
    params = {"i": approval_id, "to": to_status, "br": reason}
    if touch:
        sets += f", {touch} = :t"
        params["t"] = _now()
    placeholders = ", ".join(f":f{n}" for n in range(len(from_statuses)))
    params.update({f"f{n}": s for n, s in enumerate(from_statuses)})
    with get_db_engine().begin() as conn:
        updated = conn.execute(
            text(f"UPDATE approvals SET {sets} WHERE id = :i AND status IN ({placeholders})"),
            params,
        )
        return updated.rowcount == 1


def approve(approval_id: int, publish_after: str | None = None) -> bool:
    """UI-only action. Re-checks the creator block before approving."""
    item = get_approval(approval_id)
    if item is None:
        return False
    reason = creator_block_reason(item["creator_id"])
    if reason:
        _set_status(approval_id, ("pending", "approved"), "blocked", reason=reason)
        return False
    # Single UPDATE: status and publish_after must land atomically, otherwise
    # the publisher thread can catch the item approved-with-NULL-slot and
    # publish it immediately instead of at the scheduled time.
    with get_db_engine().begin() as conn:
        updated = conn.execute(
            text(
                "UPDATE approvals SET status = 'approved', blocked_reason = NULL, "
                "publish_after = :p, reviewed_at = :t "
                "WHERE id = :i AND status = 'pending'"
            ),
            {"p": publish_after, "t": _now(), "i": approval_id},
        )
        return updated.rowcount == 1


def reject(approval_id: int) -> bool:
    return _set_status(approval_id, ("pending", "blocked"), "rejected", touch="reviewed_at")


def unblock(approval_id: int) -> bool:
    """Re-evaluate a blocked item (e.g. after permission status was fixed)."""
    item = get_approval(approval_id)
    if item is None or item["status"] != "blocked":
        return False
    if creator_block_reason(item["creator_id"]):
        return False
    return _set_status(approval_id, ("blocked",), "pending")


def mark_publishing(approval_id: int) -> bool:
    return _set_status(approval_id, ("approved",), "publishing")


def mark_published(approval_id: int) -> bool:
    return _set_status(approval_id, ("publishing",), "published", touch="published_at")


def mark_publish_failed(approval_id: int, reason: str) -> bool:
    return _set_status(approval_id, ("publishing",), "publish_failed", reason=reason)


def approvals_summary() -> dict:
    with get_db_engine().connect() as conn:
        rows = conn.execute(
            text("SELECT status, COUNT(*) FROM approvals GROUP BY status")
        ).fetchall()
    counts = {r[0]: r[1] for r in rows}
    return {
        "pending": counts.get("pending", 0),
        "blocked": counts.get("blocked", 0),
        "approved": counts.get("approved", 0),
        "published": counts.get("published", 0),
        "failed": counts.get("publish_failed", 0),
    }
