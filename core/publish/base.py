"""Connector interface.

A connector publishes ONE approved item to ONE channel. Connectors are built
once here in core and never inside engines; only core/publish/gate.py may
import concrete connector modules (lint-enforced).

Staged mode: a connector that is not fully credentialed/approved yet performs
every step it can and returns PublishResult(staged=True) instead of the final
publish call. Approval flow, scheduling, and records behave identically, so
platform approval later is plug-and-play.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


class PublishError(RuntimeError):
    pass


@dataclass
class PublishResult:
    platform: str
    staged: bool
    remote_id: str | None = None
    remote_url: str | None = None
    detail: str = ""


class Connector(ABC):
    platform: str

    @abstractmethod
    def is_ready(self, channel: dict) -> tuple[bool, str]:
        """(True, "") when fully credentialed for real publishing, else
        (False, why) — the gate then runs it staged."""

    @abstractmethod
    def publish(self, media_path: Path, title: str, description: str,
                channel: dict, staged: bool) -> PublishResult:
        """Publish (or stage) the media. Raises PublishError on failure."""
