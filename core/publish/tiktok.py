"""TikTok connector: interface stub only (Phase-later by design)."""

from __future__ import annotations

from pathlib import Path

from core.publish.base import Connector, PublishResult


class TikTokConnector(Connector):
    platform = "tiktok"

    def is_ready(self, channel: dict) -> tuple[bool, str]:
        return False, "TikTok connector is a stub (planned, not built)"

    def publish(self, media_path: Path, title: str, description: str,
                channel: dict, staged: bool) -> PublishResult:
        return PublishResult(
            platform=self.platform, staged=True,
            detail="staged: TikTok connector not implemented yet",
        )
