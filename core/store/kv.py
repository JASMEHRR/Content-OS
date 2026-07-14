"""Engine-scoped key/value store (JSON values).

This is where engine-private persistent state lives (e.g. rezclips'
used-segments registry after adoption). Scoping by engine name keeps
engines isolated from each other's state.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text

from core.store.db import get_db_engine


def kv_get(engine: str, key: str, default: Any = None) -> Any:
    with get_db_engine().connect() as conn:
        row = conn.execute(
            text("SELECT value FROM kv WHERE engine = :e AND key = :k"),
            {"e": engine, "k": key},
        ).fetchone()
    if row is None:
        return default
    return json.loads(row[0])


def kv_set(engine: str, key: str, value: Any) -> None:
    payload = json.dumps(value)
    with get_db_engine().begin() as conn:
        conn.execute(
            text(
                "INSERT INTO kv (engine, key, value) VALUES (:e, :k, :v) "
                "ON CONFLICT (engine, key) DO UPDATE SET value = :v"
            ),
            {"e": engine, "k": key, "v": payload},
        )


def kv_delete(engine: str, key: str) -> None:
    with get_db_engine().begin() as conn:
        conn.execute(
            text("DELETE FROM kv WHERE engine = :e AND key = :k"),
            {"e": engine, "k": key},
        )
