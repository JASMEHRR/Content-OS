from datetime import datetime

import pytest

import core.compliance.rules as rules_mod
from core.compliance import run_compliance
from core.publish.calendar import next_slot, slots_for_date


@pytest.fixture
def rules_root(tmp_path, monkeypatch):
    monkeypatch.setattr(rules_mod, "REPO_ROOT", tmp_path)
    return tmp_path


def _write_rules(root, engine, content):
    d = root / "engines" / engine
    d.mkdir(parents=True, exist_ok=True)
    (d / "publish_rules.toml").write_text(content, encoding="utf-8")


def test_no_rules_file_passes(rules_root):
    assert run_compliance("norules", "Any title", "any desc") == (True, "")


def test_banned_terms_block(rules_root):
    _write_rules(rules_root, "strict", '[rules]\nbanned_terms = ["forbidden"]\n')
    ok, reason = run_compliance("strict", "A Forbidden Word", "desc")
    assert ok is False and "forbidden" in reason
    assert run_compliance("strict", "Clean title", "clean desc") == (True, "")


def test_title_length_blocks(rules_root):
    _write_rules(rules_root, "short", "[rules]\nmax_title_length = 10\n")
    ok, reason = run_compliance("short", "This title is definitely too long", "")
    assert ok is False and "max_title_length" in reason


def test_malformed_rules_fail_closed(rules_root):
    _write_rules(rules_root, "broken", "not [valid toml ===")
    ok, reason = run_compliance("broken", "t", "d")
    assert ok is False and "malformed" in reason


def test_llm_check_fails_closed_without_provider(rules_root, tmp_platform):
    _write_rules(rules_root, "mature", "[rules]\nllm_check = true\n")
    ok, reason = run_compliance("mature", "t", "d")
    assert ok is False and "no provider available" in reason


# ---------- calendar ----------

def _channel(channel_id=1, times=None, jitter=25):
    return {"id": channel_id,
            "config": {"calendar": {"times": times or ["10:00", "18:00"],
                                    "jitter_minutes": jitter}}}


def test_slots_jitter_within_bounds_and_deterministic():
    day = datetime(2026, 7, 14)
    slots_a = slots_for_date(_channel(1), day)
    assert slots_a == slots_for_date(_channel(1), day)  # deterministic
    assert len(slots_a) == 2
    base_10 = datetime(2026, 7, 14, 10, 0)
    assert abs((slots_a[0] - base_10).total_seconds()) <= 25 * 60


def test_channels_never_share_identical_times():
    day = datetime(2026, 7, 14)
    a = slots_for_date(_channel(1), day)
    b = slots_for_date(_channel(2), day)
    assert not set(a) & set(b)


def test_next_slot_is_in_the_future():
    after = datetime(2026, 7, 14, 23, 30)
    slot = next_slot(_channel(1), after)
    assert slot > after


def test_degenerate_calendar_falls_back():
    channel = {"id": 1, "config": {"calendar": {"times": ["nonsense"], "jitter_minutes": 0}}}
    after = datetime(2026, 7, 14, 12, 0)
    assert next_slot(channel, after) > after
