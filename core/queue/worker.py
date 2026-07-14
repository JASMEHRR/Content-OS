"""Queue worker: executes jobs on a background thread.

- Global concurrency defaults to 1 (this machine renders one video at a time).
- Per-engine quota (default 1 running job per engine) means one engine can
  never starve others: with a free slot, the claim skips engines already at
  quota, so queued engines interleave by priority then FIFO.
- Handlers are registered per job kind; core registers its render handlers,
  engines never register handlers directly (they submit jobs via JobContext).
"""

from __future__ import annotations

import logging
import threading
import traceback
from typing import Callable

from core.queue.jobs import (
    Job,
    claim_next_job,
    finish_job,
    recover_orphaned_running_jobs,
    running_count_by_engine,
)

log = logging.getLogger("core.queue")

Handler = Callable[[Job], dict | None]

_handlers: dict[str, Handler] = {}


def register_handler(kind: str, handler: Handler) -> None:
    if kind in _handlers and _handlers[kind] is not handler:
        raise ValueError(f"job kind {kind!r} already has a handler")
    _handlers[kind] = handler


class QueueWorker:
    def __init__(self, concurrency: int = 1, per_engine_quota: int = 1, poll_seconds: float = 2.0):
        self.concurrency = concurrency
        self.per_engine_quota = per_engine_quota
        self.poll_seconds = poll_seconds
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    def start(self) -> None:
        recovered = recover_orphaned_running_jobs()
        if recovered:
            log.warning("Recovered %d orphaned running job(s) back to pending", recovered)
        self._stop.clear()
        for i in range(self.concurrency):
            t = threading.Thread(target=self._loop, name=f"queue-worker-{i}", daemon=True)
            t.start()
            self._threads.append(t)
        log.info("Queue worker started (concurrency=%d)", self.concurrency)

    def stop(self, timeout: float = 10.0) -> None:
        self._stop.set()
        for t in self._threads:
            t.join(timeout=timeout)
        self._threads.clear()

    def _loop(self) -> None:
        while not self._stop.is_set():
            job = self._claim()
            if job is None:
                self._stop.wait(self.poll_seconds)
                continue
            self._execute(job)

    def _claim(self) -> Job | None:
        at_quota = {
            engine
            for engine, count in running_count_by_engine().items()
            if count >= self.per_engine_quota
        }
        return claim_next_job(at_quota)

    def _execute(self, job: Job) -> None:
        handler = _handlers.get(job.kind)
        if handler is None:
            finish_job(job.id, error=f"no handler registered for job kind {job.kind!r}")
            log.error("Job %d (%s/%s): no handler", job.id, job.engine, job.kind)
            return
        log.info("Job %d (%s/%s) starting", job.id, job.engine, job.kind)
        try:
            result = handler(job)
        except Exception as exc:
            log.error("Job %d failed: %s\n%s", job.id, exc, traceback.format_exc())
            finish_job(job.id, error=str(exc))
            return
        finish_job(job.id, result=result)
        log.info("Job %d done", job.id)

    def run_pending_once(self) -> int:
        """Synchronously drain the queue (tests and CLI). Returns jobs executed."""
        executed = 0
        while True:
            job = self._claim()
            if job is None:
                return executed
            self._execute(job)
            executed += 1
