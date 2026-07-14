"""clip_jobs dashboard panel: campaign inbox + one-click creator registry."""

from __future__ import annotations

from core.api import EngineKV, add_creator

STATUSES = ("new", "applied", "accepted", "paid", "ignored")

_kv = EngineKV("clip_jobs")


def get_panel_context() -> dict:
    inbox = _kv.get("inbox", {})
    campaigns = sorted(inbox.values(), key=lambda c: (c["status"] != "new", c["title"]))
    return {
        "campaigns": campaigns,
        "last_fetch": _kv.get("last_fetch"),
        "statuses": STATUSES,
    }


def handle_action(form: dict) -> None:
    action = form.get("action")
    campaign_id = form.get("campaign_id", "")
    inbox = _kv.get("inbox", {})
    campaign = inbox.get(campaign_id)
    if campaign is None:
        raise ValueError(f"unknown campaign {campaign_id!r}")

    if action == "set_status":
        status = form.get("status", "")
        if status not in STATUSES:
            raise ValueError(f"bad status {status!r}")
        campaign["status"] = status
    elif action == "set_fields":
        for field in ("payment", "deadline", "notes"):
            if field in form:
                campaign[field] = form[field][:500]
    elif action == "add_creator":
        # permission starts at 'none': the approval queue blocks content for
        # this creator until permission is recorded in Settings.
        try:
            add_creator(campaign["title"][:60], platform=campaign["source"],
                        notes=f"from campaign: {campaign['url']} ({campaign['rate']})")
        except ValueError as exc:  # duplicate — fine, note it on the campaign
            campaign["notes"] = (campaign.get("notes", "") + f" [{exc}]")[:500]
        campaign["creator_added"] = True
    else:
        raise ValueError(f"unknown action {action!r}")

    inbox[campaign_id] = campaign
    _kv.set("inbox", inbox)
