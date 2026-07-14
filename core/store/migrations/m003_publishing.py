"""Publishing schema: channels, approval queue, creator registry, upload log."""


def upgrade(conn) -> None:
    conn.exec_driver_sql(
        """
        CREATE TABLE channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            platform TEXT NOT NULL,             -- youtube | instagram | pinterest | tiktok
            enabled INTEGER NOT NULL DEFAULT 1,
            config TEXT NOT NULL DEFAULT '{}',  -- JSON: voice, quota values, calendar,
                                                -- credential key names, staged flag
            created_at TEXT NOT NULL
        )
        """
    )
    conn.exec_driver_sql(
        """
        CREATE TABLE creators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            handle TEXT NOT NULL UNIQUE,
            platform TEXT NOT NULL DEFAULT '',
            permission_status TEXT NOT NULL DEFAULT 'none',  -- official | written | none
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.exec_driver_sql(
        """
        CREATE TABLE approvals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            engine TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            media_path TEXT NOT NULL,
            thumbnail_path TEXT,
            channel_id INTEGER REFERENCES channels(id),
            creator_id INTEGER REFERENCES creators(id),
            status TEXT NOT NULL DEFAULT 'pending',
            -- pending | approved | rejected | blocked | publishing | published | publish_failed
            blocked_reason TEXT,
            publish_after TEXT,                 -- scheduled slot (UTC iso); NULL = asap
            metadata TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            reviewed_at TEXT,
            published_at TEXT
        )
        """
    )
    conn.exec_driver_sql("CREATE INDEX ix_approvals_status ON approvals (status, id)")
    conn.exec_driver_sql(
        """
        CREATE TABLE uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            approval_id INTEGER NOT NULL REFERENCES approvals(id),
            channel_id INTEGER REFERENCES channels(id),
            platform TEXT NOT NULL,
            remote_id TEXT,                     -- video id / media id / pin id
            remote_url TEXT,
            staged INTEGER NOT NULL DEFAULT 0,  -- 1 = staged mode, no real publish
            uploaded_at TEXT NOT NULL
        )
        """
    )
