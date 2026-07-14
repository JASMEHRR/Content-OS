import pytest

from core.queue import (
    QueueWorker,
    cancel_job,
    get_job,
    queue_summary,
    register_handler,
    submit_job,
)
from core.queue.jobs import claim_next_job, recover_orphaned_running_jobs
from core.queue.worker import _handlers


@pytest.fixture(autouse=True)
def _clean_handlers():
    saved = dict(_handlers)
    yield
    _handlers.clear()
    _handlers.update(saved)


def test_submit_and_get(tmp_platform):
    job_id = submit_job("demo", "t_noop", {"x": 1}, priority=60)
    job = get_job(job_id)
    assert job.status == "pending" and job.payload == {"x": 1} and job.priority == 60


def test_priority_order_and_claim(tmp_platform):
    low = submit_job("demo", "t_noop", {}, priority=10)
    high = submit_job("demo", "t_noop", {}, priority=90)
    claimed = claim_next_job(set())
    assert claimed.id == high
    assert get_job(high).status == "running"
    assert get_job(low).status == "pending"


def test_per_engine_quota_fairness(tmp_platform):
    submit_job("hog", "t_noop", {}, priority=90)
    submit_job("hog", "t_noop", {}, priority=90)
    submit_job("polite", "t_noop", {}, priority=10)
    first = claim_next_job(set())
    assert first.engine == "hog"
    # hog is now at quota; despite higher priority pending, polite gets the slot
    second = claim_next_job({"hog"})
    assert second.engine == "polite"


def test_worker_executes_and_records_result(tmp_platform):
    register_handler("t_ok", lambda job: {"doubled": job.payload["n"] * 2})
    job_id = submit_job("demo", "t_ok", {"n": 21})
    executed = QueueWorker().run_pending_once()
    assert executed == 1
    job = get_job(job_id)
    assert job.status == "done" and job.result == {"doubled": 42} and job.progress == 1.0


def test_worker_failure_path(tmp_platform):
    def boom(job):
        raise RuntimeError("render exploded")

    register_handler("t_boom", boom)
    job_id = submit_job("demo", "t_boom", {})
    QueueWorker().run_pending_once()
    job = get_job(job_id)
    assert job.status == "failed" and "render exploded" in job.error


def test_missing_handler_fails_job(tmp_platform):
    job_id = submit_job("demo", "t_unknown_kind", {})
    QueueWorker().run_pending_once()
    assert get_job(job_id).status == "failed"


def test_cancel_pending_only(tmp_platform):
    job_id = submit_job("demo", "t_noop", {})
    assert cancel_job(job_id) is True
    assert get_job(job_id).status == "cancelled"
    assert cancel_job(job_id) is False  # already cancelled


def test_orphan_recovery(tmp_platform):
    job_id = submit_job("demo", "t_noop", {})
    claim_next_job(set())
    assert get_job(job_id).status == "running"
    assert recover_orphaned_running_jobs() == 1
    assert get_job(job_id).status == "pending"


def test_summary_counts(tmp_platform):
    submit_job("demo", "t_noop", {})
    summary = queue_summary()
    assert summary["pending"] == 1 and summary["running"] == 0
