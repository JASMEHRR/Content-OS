"""Engine system: scaffolding, discovery, the runner job, and per-engine pages."""

import shutil

import pytest

from core.queue import QueueWorker, get_job
from core.registry import ENGINES_DIR, discover_engines, load_engine
from core.runner import register_engine_runner, request_engine_run
from core.scaffold import new_engine
from core.store import get_engine_state, set_engine_state


@pytest.fixture(autouse=True)
def _runner(tmp_platform):
    from core.queue.worker import _handlers

    saved = dict(_handlers)
    _handlers.clear()
    register_engine_runner()
    yield
    _handlers.clear()
    _handlers.update(saved)


def test_demo_engine_discovered_and_loadable():
    manifests = {m.name: m for m in discover_engines()}
    assert "demo" in manifests
    assert manifests["demo"].compatible
    engine = load_engine(manifests["demo"])
    assert engine.name == "demo"


def test_template_not_discovered():
    assert "_template" not in {m.name for m in discover_engines()}


def test_scaffold_generates_runnable_engine(tmp_platform):
    """Exit criterion 3: `contentos new-engine X` yields a passing smoke test."""
    target = None
    try:
        target = new_engine("scaffoldcheck")
        manifests = {m.name: m for m in discover_engines()}
        assert "scaffoldcheck" in manifests
        engine = load_engine(manifests["scaffoldcheck"])
        from core.api import make_job_context

        engine.smoke_test(make_job_context("scaffoldcheck"))
    finally:
        if target and target.exists():
            shutil.rmtree(target)


def test_scaffold_validates_names(tmp_platform):
    with pytest.raises(ValueError):
        new_engine("_private")
    with pytest.raises(ValueError):
        new_engine("bad name")
    with pytest.raises(ValueError):
        new_engine("demo")  # exists


def test_engine_run_job_updates_state(tmp_platform):
    target = None
    try:
        target = new_engine("runnertest")
        job_id = request_engine_run("runnertest", params={"hello": 1})
        assert get_engine_state("runnertest")["status"] == "queued"
        QueueWorker().run_pending_once()
        job = get_job(job_id)
        assert job.status == "done", job.error
        state = get_engine_state("runnertest")
        assert state["status"] == "idle" and state["last_run_at"] is not None
    finally:
        if target and target.exists():
            shutil.rmtree(target)


def test_disabled_engine_refuses_run(tmp_platform):
    set_engine_state("demo", enabled=False)
    with pytest.raises(ValueError, match="disabled"):
        request_engine_run("demo")
    set_engine_state("demo", enabled=True)


def test_unknown_engine_refuses_run(tmp_platform):
    with pytest.raises(ValueError, match="no engine"):
        request_engine_run("ghost")
