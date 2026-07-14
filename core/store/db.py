"""SQLite store: connection management, migration runner, engine state.

Schema changes are numbered migration scripts in core/store/migrations/.
Each defines upgrade(conn) taking a raw DBAPI connection. The runner applies
pending ones in order inside a transaction and records schema_version.
"""

from __future__ import annotations

import importlib
import logging
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from sqlalchemy import Engine as SAEngine
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from core.config import get_settings

log = logging.getLogger("core.store")

MIGRATIONS_PKG = "core.store.migrations"
MIGRATIONS_DIR = Path(__file__).parent / "migrations"

_engine: SAEngine | None = None
_session_factory: sessionmaker | None = None


def _make_engine(db_path: Path) -> SAEngine:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )

    # WAL: three threads write (worker, publisher, request handlers); the
    # default rollback journal blocks readers during writes.
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def _set_wal(dbapi_conn, _record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()

    return engine


def get_db_engine() -> SAEngine:
    global _engine
    if _engine is None:
        _engine = _make_engine(get_settings().db_path)
    return _engine


def reset_db_engine() -> None:
    """Dispose the cached engine (tests / settings changes)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


@contextmanager
def session_scope() -> Iterator[Session]:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_db_engine(), expire_on_commit=False)
    session = _session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _migration_files() -> list[str]:
    names = sorted(
        p.stem for p in MIGRATIONS_DIR.glob("m*.py") if p.stem != "__init__"
    )
    return names


def init_db() -> None:
    """Create schema_version if missing and apply pending migrations in order."""
    engine = get_db_engine()
    with engine.begin() as conn:
        conn.execute(
            text("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
        )
        row = conn.execute(text("SELECT version FROM schema_version")).fetchone()
        current = row[0] if row else 0
        if row is None:
            conn.execute(text("INSERT INTO schema_version (version) VALUES (0)"))

    for name in _migration_files():
        number = int(name[1:4])
        if number <= current:
            continue
        module = importlib.import_module(f"{MIGRATIONS_PKG}.{name}")
        with engine.begin() as conn:
            module.upgrade(conn)
            conn.execute(
                text("UPDATE schema_version SET version = :v"), {"v": number}
            )
        log.info("Applied migration %s", name)
        current = number


def get_engine_state(name: str) -> dict:
    """Return engine runtime state, creating the default row on first sight."""
    with get_db_engine().begin() as conn:
        row = conn.execute(
            text("SELECT name, enabled, status, last_run_at FROM engine_state WHERE name = :n"),
            {"n": name},
        ).fetchone()
        if row is None:
            conn.execute(
                text("INSERT INTO engine_state (name, enabled, status) VALUES (:n, 1, 'idle')"),
                {"n": name},
            )
            return {"name": name, "enabled": True, "status": "idle", "last_run_at": None}
    return {
        "name": row[0],
        "enabled": bool(row[1]),
        "status": row[2],
        "last_run_at": row[3],
    }


def set_engine_state(
    name: str,
    *,
    enabled: bool | None = None,
    status: str | None = None,
    touch_last_run: bool = False,
) -> None:
    get_engine_state(name)  # ensure row exists
    sets, params = [], {"n": name}
    if enabled is not None:
        sets.append("enabled = :e")
        params["e"] = 1 if enabled else 0
    if status is not None:
        sets.append("status = :s")
        params["s"] = status
    if touch_last_run:
        sets.append("last_run_at = :t")
        params["t"] = datetime.now(timezone.utc).isoformat()
    if not sets:
        return
    with get_db_engine().begin() as conn:
        conn.execute(
            text(f"UPDATE engine_state SET {', '.join(sets)} WHERE name = :n"), params
        )
