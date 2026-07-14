"""Publisher loop: background thread that publishes approved items when due.

An item is due when publish_after is NULL (asap) or in the past. All actual
publishing goes through the gate; this loop only decides WHEN.
"""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone

from core.approvals import list_approvals

log = logging.getLogger("core.publish.publisher")


def due_approved_items() -> list[dict]:
    now = datetime.now(timezone.utc).isoformat()
    return [
        item for item in list_approvals(status="approved")
        if item["publish_after"] is None or item["publish_after"] <= now
    ]


class Publisher:
    def __init__(self, poll_seconds: float = 30.0):
        self.poll_seconds = poll_seconds
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="publisher", daemon=True)
        self._thread.start()
        log.info("Publisher loop started")

    def stop(self, timeout: float = 10.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=timeout)
            self._thread = None

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.publish_due_once()
            except Exception:  # loop must survive anything
                log.exception("Publisher tick failed")
            self._stop.wait(self.poll_seconds)

    def publish_due_once(self) -> int:
        """Publish everything due right now (also used by tests). Returns count."""
        from core.publish.gate import publish_approved  # gate is the only connector door

        published = 0
        for item in due_approved_items():
            publish_approved(item["id"])
            published += 1
        return published
