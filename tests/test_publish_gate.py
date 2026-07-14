"""The gating contract: nothing publishes without UI approval; creator
permission 'none' blocks; compliance blocks; connectors run staged when not
credentialed. These tests exercise the REAL gate with staged connectors."""

import pytest
from sqlalchemy import text

from core.approvals import (
    approve,
    get_approval,
    list_approvals,
    reject,
    submit_approval,
    unblock,
)
from core.creators import add_creator, update_creator
from core.publish.channels import add_channel
from core.publish.gate import channel_readiness, publish_approved
from core.publish.publisher import Publisher, due_approved_items
from core.store.db import get_db_engine


@pytest.fixture
def media(tmp_path):
    f = tmp_path / "clip.mp4"
    f.write_bytes(b"fake video bytes")
    return f


@pytest.fixture
def yt_channel(tmp_platform):
    # No client secret configured -> connector runs staged
    return add_channel("test-yt", "youtube")


def _uploads():
    with get_db_engine().connect() as conn:
        rows = conn.execute(
            text("SELECT approval_id, platform, staged FROM uploads")
        ).fetchall()
    return [{"approval_id": r[0], "platform": r[1], "staged": bool(r[2])} for r in rows]


def test_full_staged_publish_path(tmp_platform, media, yt_channel):
    approval_id = submit_approval("demo", "Test clip", media, channel_id=yt_channel)
    assert get_approval(approval_id)["status"] == "pending"

    assert approve(approval_id) is True
    result = publish_approved(approval_id)
    assert result["ok"] is True and result["staged"] is True

    item = get_approval(approval_id)
    assert item["status"] == "published"
    assert _uploads() == [{"approval_id": approval_id, "platform": "youtube", "staged": True}]


def test_unapproved_items_cannot_publish(tmp_platform, media, yt_channel):
    approval_id = submit_approval("demo", "Sneaky", media, channel_id=yt_channel)
    result = publish_approved(approval_id)  # still pending
    assert result["ok"] is False and "not approved" in result["reason"]
    assert get_approval(approval_id)["status"] == "pending"
    assert _uploads() == []

    reject(approval_id)
    result = publish_approved(approval_id)
    assert result["ok"] is False
    assert _uploads() == []


def test_creator_none_blocks_at_submit_and_approve(tmp_platform, media, yt_channel):
    creator_id = add_creator("someguy", permission_status="none")
    approval_id = submit_approval("demo", "Clip of someguy", media,
                                  channel_id=yt_channel, creator_id=creator_id)
    item = get_approval(approval_id)
    assert item["status"] == "blocked"
    assert "someguy" in item["blocked_reason"]

    assert approve(approval_id) is False  # can't approve a blocked item

    # permission recorded -> unblock -> normal flow works
    update_creator(creator_id, permission_status="written")
    assert unblock(approval_id) is True
    assert approve(approval_id) is True
    assert publish_approved(approval_id)["ok"] is True


def test_permission_revoked_after_approval_still_blocks(tmp_platform, media, yt_channel):
    creator_id = add_creator("flaky", permission_status="official")
    approval_id = submit_approval("demo", "Clip", media,
                                  channel_id=yt_channel, creator_id=creator_id)
    assert approve(approval_id) is True

    update_creator(creator_id, permission_status="none")  # revoked post-approval
    result = publish_approved(approval_id)
    assert result["ok"] is False and "creator re-check" in result["reason"]
    assert get_approval(approval_id)["status"] == "publish_failed"
    assert _uploads() == []


def test_no_channel_fails_clearly(tmp_platform, media):
    approval_id = submit_approval("demo", "Homeless clip", media)
    approve(approval_id)
    result = publish_approved(approval_id)
    assert result["ok"] is False and "no channel" in result["reason"]


def test_vanished_media_fails(tmp_platform, media, yt_channel):
    approval_id = submit_approval("demo", "Ghost", media, channel_id=yt_channel)
    approve(approval_id)
    media.unlink()
    result = publish_approved(approval_id)
    assert result["ok"] is False and "vanished" in result["reason"]


def test_channel_readiness_reports_missing_oauth(tmp_platform, yt_channel):
    from core.publish.channels import get_channel

    ready, why = channel_readiness(get_channel(yt_channel))
    assert ready is False and "client secret" in why


def test_publisher_publishes_only_due_items(tmp_platform, media, yt_channel):
    due_id = submit_approval("demo", "Due now", media, channel_id=yt_channel)
    approve(due_id)  # publish_after stays NULL via direct approve() = asap

    later_id = submit_approval("demo", "Later", media, channel_id=yt_channel)
    approve(later_id, publish_after="2999-01-01T00:00:00+00:00")

    assert {i["id"] for i in due_approved_items()} == {due_id}
    published = Publisher().publish_due_once()
    assert published == 1
    assert get_approval(due_id)["status"] == "published"
    assert get_approval(later_id)["status"] == "approved"
