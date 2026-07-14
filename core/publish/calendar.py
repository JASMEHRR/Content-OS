"""Per-channel posting calendars with jitter.

Channel config example:
  "calendar": {"times": ["10:00", "18:00"], "jitter_minutes": 25}

Jitter is deterministic per (channel, date, slot) so repeated scheduling is
stable, but different channels sharing the same nominal times never post at
identical moments.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, time, timedelta, timezone

DEFAULT_CALENDAR = {"times": ["11:00", "19:00"], "jitter_minutes": 25}


def _jitter_minutes(channel_id: int, date_str: str, slot: str, spread: int) -> int:
    if spread <= 0:
        return 0
    digest = hashlib.sha256(f"{channel_id}|{date_str}|{slot}".encode()).digest()
    return int.from_bytes(digest[:4], "big") % (2 * spread + 1) - spread


def slots_for_date(channel: dict, date: datetime) -> list[datetime]:
    """Jittered posting datetimes (local time) for one channel on one date."""
    calendar = channel["config"].get("calendar") or DEFAULT_CALENDAR
    times = calendar.get("times") or DEFAULT_CALENDAR["times"]
    spread = int(calendar.get("jitter_minutes", DEFAULT_CALENDAR["jitter_minutes"]))
    date_str = date.strftime("%Y-%m-%d")
    slots = []
    for slot in times:
        try:
            hour, minute = (int(x) for x in slot.split(":"))
            base = datetime.combine(date.date(), time(hour, minute))
        except ValueError:
            continue  # malformed slot string; skip rather than crash scheduling
        offset = _jitter_minutes(channel["id"], date_str, slot, spread)
        # +channel_id seconds: hard guarantee that channels never share an
        # identical posting moment even if their jittered minutes collide.
        slots.append(base + timedelta(minutes=offset, seconds=channel["id"] % 60))
    return sorted(slots)


def next_slot_utc_iso(channel: dict, after: datetime | None = None) -> str:
    """next_slot as a UTC ISO string (approvals.publish_after format)."""
    local = next_slot(channel, after).astimezone()  # attach local tz
    return local.astimezone(timezone.utc).isoformat()


def next_slot(channel: dict, after: datetime | None = None) -> datetime:
    """The next free posting datetime for this channel, searching forward."""
    after = after or datetime.now()
    for day_offset in range(0, 14):
        day = after + timedelta(days=day_offset)
        for slot in slots_for_date(channel, day):
            if slot > after:
                return slot
    # Degenerate calendar (no valid times): post an hour out rather than never.
    return after + timedelta(hours=1)
