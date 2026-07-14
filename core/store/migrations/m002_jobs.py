"""Render queue jobs."""


def upgrade(conn) -> None:
    conn.exec_driver_sql(
        """
        CREATE TABLE jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            engine TEXT NOT NULL,
            kind TEXT NOT NULL,
            priority INTEGER NOT NULL DEFAULT 50,
            status TEXT NOT NULL DEFAULT 'pending',
            payload TEXT NOT NULL DEFAULT '{}',
            progress REAL NOT NULL DEFAULT 0.0,
            error TEXT,
            result TEXT,
            created_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT
        )
        """
    )
    conn.exec_driver_sql("CREATE INDEX ix_jobs_status ON jobs (status, priority DESC, id)")
