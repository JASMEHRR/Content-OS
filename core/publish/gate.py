"""THE publish chokepoint.

This is the ONLY module allowed to import concrete connectors
(tests/test_isolation.py enforces it). Every publishing path in the platform
funnels through publish_approved(), which requires:

  1. the item to be status 'approved' (set only by the dashboard UI),
  2. the creator permission re-check to pass (a permission revoked after
     approval still blocks),
  3. the engine's compliance rules to pass,
  4. a bound, enabled channel.

Connectors run staged automatically when not fully credentialed.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from core.approvals import (
    creator_block_reason,
    get_approval,
    mark_publish_failed,
    mark_published,
    mark_publishing,
)
from core.compliance import run_compliance
from core.publish.base import Connector, PublishError, PublishResult
from core.publish.channels import get_channel
from core.publish.instagram import InstagramConnector
from core.publish.pinterest import PinterestConnector
from core.publish.tiktok import TikTokConnector
from core.publish.youtube import YouTubeConnector
from core.store.db import get_db_engine

log = logging.getLogger("core.publish.gate")

_CONNECTORS: dict[str, Connector] = {
    c.platform: c
    for c in (YouTubeConnector(), InstagramConnector(), PinterestConnector(), TikTokConnector())
}


def _record_upload(approval_id: int, channel_id: int | None, result: PublishResult) -> None:
    with get_db_engine().begin() as conn:
        conn.execute(
            text(
                "INSERT INTO uploads (approval_id, channel_id, platform, remote_id, "
                "remote_url, staged, uploaded_at) VALUES (:a, :c, :p, :ri, :ru, :s, :t)"
            ),
            {
                "a": approval_id, "c": channel_id, "p": result.platform,
                "ri": result.remote_id, "ru": result.remote_url,
                "s": 1 if result.staged else 0,
                "t": datetime.now(timezone.utc).isoformat(),
            },
        )


def _fail(approval_id: int, reason: str) -> dict:
    mark_publish_failed(approval_id, reason)
    log.error("Publish of approval %d failed: %s", approval_id, reason)
    return {"ok": False, "staged": False, "reason": reason}


def publish_approved(approval_id: int) -> dict:
    """Publish one approved item. Returns {ok, staged, reason/result}."""
    item = get_approval(approval_id)
    if item is None:
        return {"ok": False, "staged": False, "reason": f"no approval {approval_id}"}
    if item["status"] != "approved":
        return {"ok": False, "staged": False,
                "reason": f"approval {approval_id} is {item['status']!r}, not approved"}

    if not mark_publishing(approval_id):  # atomic claim; loses races safely
        return {"ok": False, "staged": False, "reason": "already being published"}

    reason = creator_block_reason(item["creator_id"])
    if reason:
        return _fail(approval_id, f"creator re-check: {reason}")

    ok, reason = run_compliance(item["engine"], item["title"], item["description"])
    if not ok:
        return _fail(approval_id, f"compliance: {reason}")

    if item["channel_id"] is None:
        return _fail(approval_id, "no channel bound to this approval")
    channel = get_channel(item["channel_id"])
    if channel is None or not channel["enabled"]:
        return _fail(approval_id, f"channel {item['channel_id']} missing or disabled")

    connector = _CONNECTORS.get(channel["platform"])
    if connector is None:
        return _fail(approval_id, f"no connector for platform {channel['platform']!r}")

    media_path = Path(item["media_path"])
    if not media_path.exists():
        return _fail(approval_id, f"media file vanished: {media_path}")

    ready, why_not = connector.is_ready(channel)
    staged = not ready
    try:
        result = connector.publish(
            media_path, item["title"], item["description"], channel, staged=staged
        )
    except PublishError as exc:
        return _fail(approval_id, str(exc))

    _record_upload(approval_id, channel["id"], result)
    mark_published(approval_id)
    log.info(
        "Approval %d %s via %s: %s", approval_id,
        "STAGED" if result.staged else "published", result.platform,
        result.detail or result.remote_url,
    )
    return {"ok": True, "staged": result.staged,
            "detail": result.detail, "remote_url": result.remote_url,
            "why_staged": why_not if staged else ""}


def channel_readiness(channel: dict) -> tuple[bool, str]:
    """For channel-health UI: is this channel ready for real publishing?"""
    connector = _CONNECTORS.get(channel["platform"])
    if connector is None:
        return False, f"no connector for {channel['platform']!r}"
    return connector.is_ready(channel)


def run_channel_oauth(channel: dict) -> None:
    """Interactive OAuth for a channel (Settings UI). YouTube only for now."""
    if channel["platform"] != "youtube":
        raise PublishError(f"OAuth flow not implemented for {channel['platform']}")
    from core.publish.youtube import run_oauth_flow

    run_oauth_flow(channel)
