import pytest

import core.secrets.store as secrets_store
from core.config import get_settings
from core.store import init_db
from core.store.db import reset_db_engine


@pytest.fixture
def tmp_platform(tmp_path, monkeypatch):
    """Isolated platform: tmp data dir, tmp .env, fresh DB. Never touches the
    real .env or X:\\ContentOS-Data."""
    monkeypatch.setenv("CONTENTOS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(secrets_store, "ENV_FILE", tmp_path / ".env")
    get_settings.cache_clear()
    reset_db_engine()
    settings = get_settings()
    settings.ensure_dirs()
    init_db()
    yield settings
    get_settings.cache_clear()
    reset_db_engine()
