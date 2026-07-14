"""Initial schema: engine runtime state + engine-scoped key/value store."""


def upgrade(conn) -> None:
    conn.exec_driver_sql(
        """
        CREATE TABLE engine_state (
            name TEXT PRIMARY KEY,
            enabled INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'idle',
            last_run_at TEXT
        )
        """
    )
    conn.exec_driver_sql(
        """
        CREATE TABLE kv (
            engine TEXT NOT NULL,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            PRIMARY KEY (engine, key)
        )
        """
    )
