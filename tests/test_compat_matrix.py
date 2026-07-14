"""Compatibility matrix: every installed engine's smoke test runs against the
current core. This suite is the contract that core changes cannot silently
break engines."""

import pytest

from core.api import make_job_context
from core.registry import discover_engines, load_engine


def test_every_engine_smoke_test_passes(tmp_platform):
    manifests = discover_engines()
    if not manifests:
        pytest.skip("no engines installed yet (demo arrives in Phase 4)")
    failures = []
    for m in manifests:
        try:
            engine = load_engine(m)
            engine.smoke_test(make_job_context(m.name))
        except Exception as exc:
            failures.append(f"{m.name}: {exc}")
    assert not failures, "Engine smoke tests failed:\n" + "\n".join(failures)
