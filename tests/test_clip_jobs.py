"""clip_jobs: fixture parsing, inbox merge, panel actions (no network)."""

from pathlib import Path

import pytest

from engines.clip_jobs import panel
from engines.clip_jobs.engine import merge_campaigns
from engines.clip_jobs.sources import ContentRewardsSource

FIXTURE = (Path(__file__).parents[1] / "engines/clip_jobs/fixture_discover.html").read_text(
    encoding="utf-8"
)


def test_parser_extracts_campaigns():
    campaigns = ContentRewardsSource().parse(FIXTURE)
    by_title = {c["title"]: c for c in campaigns}
    assert "ROOBET UGC REPOSTING V2" in by_title
    roobet = by_title["ROOBET UGC REPOSTING V2"]
    assert roobet["rate"] == "$1.50 / 1K"
    assert roobet["budget"] == "$250,000"
    assert roobet["url"].startswith("https://contentrewards.com/campaign/")


def test_parser_survives_garbage():
    assert ContentRewardsSource().parse("<html><body>nothing here</body></html>") == []
    assert ContentRewardsSource().parse("") == []


def test_merge_preserves_tracking_fields():
    campaigns = ContentRewardsSource().parse(FIXTURE)
    inbox = merge_campaigns({}, campaigns, source_ok=True)
    cid = campaigns[0]["id"]
    inbox[cid]["status"] = "accepted"
    inbox[cid]["payment"] = "$120 pending"
    inbox = merge_campaigns(inbox, campaigns, source_ok=True)
    assert inbox[cid]["status"] == "accepted"
    assert inbox[cid]["payment"] == "$120 pending"
    assert inbox[cid]["mock"] is False


def test_panel_actions(tmp_platform):
    campaigns = ContentRewardsSource().parse(FIXTURE)
    panel._kv.set("inbox", merge_campaigns({}, campaigns, source_ok=True))
    cid = campaigns[0]["id"]

    panel.handle_action({"action": "set_status", "campaign_id": cid, "status": "applied"})
    assert panel._kv.get("inbox")[cid]["status"] == "applied"

    with pytest.raises(ValueError):
        panel.handle_action({"action": "set_status", "campaign_id": cid, "status": "hax"})
    with pytest.raises(ValueError):
        panel.handle_action({"action": "nope", "campaign_id": cid})

    panel.handle_action({"action": "add_creator", "campaign_id": cid})
    from core.creators import list_creators

    creators = list_creators()
    assert len(creators) == 1
    assert creators[0]["permission_status"] == "none"  # blocked until recorded

    context = panel.get_panel_context()
    assert len(context["campaigns"]) == len(campaigns)
