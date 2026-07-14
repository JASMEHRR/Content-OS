from core.store import get_engine_state, init_db, kv_delete, kv_get, kv_set, set_engine_state


def test_migrations_are_idempotent(tmp_platform):
    init_db()  # second run applies nothing, raises nothing
    init_db()


def test_engine_state_defaults_and_updates(tmp_platform):
    state = get_engine_state("demo")
    assert state == {"name": "demo", "enabled": True, "status": "idle", "last_run_at": None}

    set_engine_state("demo", enabled=False, status="running", touch_last_run=True)
    state = get_engine_state("demo")
    assert state["enabled"] is False
    assert state["status"] == "running"
    assert state["last_run_at"] is not None


def test_kv_roundtrip_and_scoping(tmp_platform):
    assert kv_get("a", "missing") is None
    assert kv_get("a", "missing", default=42) == 42

    kv_set("a", "k", {"used_segments": [1, 2, 3]})
    kv_set("b", "k", "other-engine-value")
    assert kv_get("a", "k") == {"used_segments": [1, 2, 3]}
    assert kv_get("b", "k") == "other-engine-value"

    kv_set("a", "k", [])  # overwrite
    assert kv_get("a", "k") == []

    kv_delete("a", "k")
    assert kv_get("a", "k") is None
    assert kv_get("b", "k") == "other-engine-value"
