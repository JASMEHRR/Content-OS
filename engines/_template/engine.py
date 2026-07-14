"""__NAME__ engine.

Engines import ONLY core.api (lint-enforced). See docs/ENGINE_API.md for the
full JobContext surface and the demo engine for a complete worked example.
"""

from core.api import Engine, JobContext


class TheEngine(Engine):
    name = "__NAME__"
    version = "0.1.0"

    def run(self, ctx: JobContext) -> None:
        """One production run. ctx.params carries run parameters; finished
        content goes to ctx.submit_for_approval(...) — never publish directly."""
        ctx.logger.info("__NAME__ run starting (params=%s)", ctx.params)
        runs = ctx.kv.get("runs", 0) + 1
        ctx.kv.set("runs", runs)
        ctx.report_progress(1.0)
        ctx.logger.info("__NAME__ run %d complete", runs)

    def smoke_test(self, ctx: JobContext) -> None:
        """Fast offline self-check; raises on failure. Runs in the
        compatibility matrix whenever core changes."""
        ctx.kv.set("smoke", {"ok": True})
        assert ctx.kv.get("smoke") == {"ok": True}
        marker = ctx.work_dir / "smoke.txt"
        marker.write_text("ok", encoding="utf-8")
        assert marker.read_text(encoding="utf-8") == "ok"
