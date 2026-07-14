"""clip_jobs — clipping-marketplace scanner.

Discovery and organization ONLY: no auto-application, no auto-messaging.
Each run fetches campaign listings and merges them into the inbox (engine KV),
preserving your per-campaign tracking fields (status, payment, deadline,
notes). The panel shows the inbox and one-clicks a campaign into the core
creator registry (permission status starts at 'none', so anything bound to
that creator stays blocked until permission is recorded).
"""

from __future__ import annotations

from datetime import datetime, timezone

from core.api import Engine, JobContext

from engines.clip_jobs.sources import MOCK_CAMPAIGNS, ContentRewardsSource

TRACKED_FIELDS = {"status": "new", "payment": "", "deadline": "", "notes": ""}


def merge_campaigns(inbox: dict, fetched: list[dict], source_ok: bool) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    for campaign in fetched:
        existing = inbox.get(campaign["id"], {})
        inbox[campaign["id"]] = {
            **TRACKED_FIELDS,
            **existing,          # keep user's tracking fields
            **campaign,          # refresh scraped facts
            "last_seen": now,
            "mock": not source_ok,
        }
    return inbox


class ClipJobsEngine(Engine):
    name = "clip_jobs"
    version = "0.1.0"

    def run(self, ctx: JobContext) -> None:
        source = ContentRewardsSource()
        fetched: list[dict] = []
        source_ok = True
        try:
            fetched = source.fetch()
        except Exception as exc:
            ctx.logger.error("contentrewards fetch failed: %s", exc)
            source_ok = False
        if not fetched:
            source_ok = False
            ctx.logger.warning("source returned no campaigns — using MOCK data (marked)")
            fetched = MOCK_CAMPAIGNS

        inbox = ctx.kv.get("inbox", {})
        if source_ok:  # real data replaces any earlier mock placeholders
            inbox = {k: v for k, v in inbox.items() if not v.get("mock")}
        inbox = merge_campaigns(inbox, fetched, source_ok)
        ctx.kv.set("inbox", inbox)
        ctx.kv.set("last_fetch", {
            "at": datetime.now(timezone.utc).isoformat(),
            "source_ok": source_ok,
            "count": len(fetched),
        })
        ctx.report_progress(1.0)
        ctx.logger.info("inbox now holds %d campaigns (source_ok=%s)", len(inbox), source_ok)

    def smoke_test(self, ctx: JobContext) -> None:
        """Offline: parser against a bundled fixture + inbox merge logic."""
        from pathlib import Path

        fixture = (Path(__file__).parent / "fixture_discover.html").read_text(encoding="utf-8")
        campaigns = ContentRewardsSource().parse(fixture)
        assert len(campaigns) >= 2, f"fixture parse found {len(campaigns)} campaigns"
        assert all(c["title"] and c["rate"] for c in campaigns)

        inbox = merge_campaigns({}, campaigns, source_ok=True)
        first = next(iter(inbox))
        inbox[first]["status"] = "applied"
        inbox = merge_campaigns(inbox, campaigns, source_ok=True)
        assert inbox[first]["status"] == "applied", "tracking fields must survive refresh"
