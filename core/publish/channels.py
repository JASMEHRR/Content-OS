"""Channel records: one per destination account (a YouTube channel, an IG
account, a Pinterest board owner). Platform credentials are referenced by
.env key names inside config, never stored in the DB.

Typical config keys by platform:
  youtube:   client_secret_env, token_file, uploads_per_day (default 6),
             quota_units_per_day (default 10000), voice, calendar
  instagram: access_token_env, ig_user_id, staged (bool), calendar
  pinterest: access_token_env, board_id, staged (bool), calendar
  calendar:  {"times": ["10:00", "18:00"], "jitter_minutes": 25}
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from core.store.db import get_db_engine

PLATFORMS = ("youtube", "instagram", "pinterest", "tiktok")

_COLS = "id, name, platform, enabled, config, created_at"


def _row(row) -> dict:
    return {
        "id": row[0], "name": row[1], "platform": row[2],
        "enabled": bool(row[3]), "config": json.loads(row[4]), "created_at": row[5],
    }


def add_channel(name: str, platform: str, config: dict | None = None) -> int:
    if platform not in PLATFORMS:
        raise ValueError(f"platform must be one of {PLATFORMS}")
    if not name.strip():
        raise ValueError("channel name is required")
    try:
        with get_db_engine().begin() as conn:
            result = conn.execute(
                text(
                    "INSERT INTO channels (name, platform, config, created_at) "
                    "VALUES (:n, :p, :c, :t)"
                ),
                {
                    "n": name.strip(), "p": platform,
                    "c": json.dumps(config or {}),
                    "t": datetime.now(timezone.utc).isoformat(),
                },
            )
            return result.lastrowid
    except IntegrityError as exc:
        raise ValueError(f"channel {name!r} already exists") from exc


def get_channel_by_name(name: str) -> dict | None:
    with get_db_engine().connect() as conn:
        row = conn.execute(
            text(f"SELECT {_COLS} FROM channels WHERE name = :n"), {"n": name.strip()}
        ).fetchone()
    return _row(row) if row else None


def get_channel(channel_id: int) -> dict | None:
    with get_db_engine().connect() as conn:
        row = conn.execute(
            text(f"SELECT {_COLS} FROM channels WHERE id = :i"), {"i": channel_id}
        ).fetchone()
    return _row(row) if row else None


def list_channels(platform: str | None = None) -> list[dict]:
    query = f"SELECT {_COLS} FROM channels"
    params = {}
    if platform:
        query += " WHERE platform = :p"
        params["p"] = platform
    with get_db_engine().connect() as conn:
        rows = conn.execute(text(query + " ORDER BY name"), params).fetchall()
    return [_row(r) for r in rows]


def update_channel(channel_id: int, *, enabled: bool | None = None,
                   config: dict | None = None) -> None:
    sets, params = [], {"i": channel_id}
    if enabled is not None:
        sets.append("enabled = :e")
        params["e"] = 1 if enabled else 0
    if config is not None:
        sets.append("config = :c")
        params["c"] = json.dumps(config)
    if not sets:
        return
    with get_db_engine().begin() as conn:
        conn.execute(text(f"UPDATE channels SET {', '.join(sets)} WHERE id = :i"), params)
