"""Per-engine publish rules + optional LLM compliance pass.

An engine may ship engines/<name>/publish_rules.toml:

    [rules]
    banned_terms = ["term1", "term2"]     # case-insensitive, title+description
    max_title_length = 100
    llm_check = false                     # true = LLM pass (rez-mature will use this)
    llm_prompt = "You review short-form video metadata for policy issues..."

No rules file = pass. The check runs inside the publish gate, after human
approval, so a rules change protects even already-approved items.
"""

from __future__ import annotations

import logging
import tomllib

from core.config import REPO_ROOT

log = logging.getLogger("core.compliance")


def _load_rules(engine: str) -> dict:
    rules_file = REPO_ROOT / "engines" / engine / "publish_rules.toml"
    if not rules_file.is_file():
        return {}
    try:
        return tomllib.loads(rules_file.read_text(encoding="utf-8")).get("rules", {})
    except (OSError, tomllib.TOMLDecodeError) as exc:
        log.error("Bad publish_rules.toml for %s: %s — failing closed", engine, exc)
        return {"_broken": str(exc)}


def run_compliance(engine: str, title: str, description: str) -> tuple[bool, str]:
    """(ok, reason). Fails closed on a broken rules file."""
    rules = _load_rules(engine)
    if not rules:
        return True, ""
    if "_broken" in rules:
        return False, f"publish_rules.toml is malformed: {rules['_broken']}"

    max_title = int(rules.get("max_title_length", 0))
    if max_title and len(title) > max_title:
        return False, f"title exceeds max_title_length ({len(title)} > {max_title})"

    text = f"{title}\n{description}".lower()
    for term in rules.get("banned_terms", []):
        if term.lower() in text:
            return False, f"banned term present: {term!r}"

    if rules.get("llm_check"):
        from core.llm import LLMUnavailable, complete

        prompt = (
            f"{rules.get('llm_prompt', 'Review this short-form video metadata for policy issues.')}\n\n"
            f"TITLE: {title}\nDESCRIPTION: {description}\n\n"
            "Reply with exactly PASS or FAIL followed by a one-line reason."
        )
        try:
            verdict = complete(prompt, max_tokens=100).strip()
        except LLMUnavailable as exc:
            # fail closed: an engine that demands an LLM pass cannot publish without one
            return False, f"LLM compliance pass required but no provider available ({exc})"
        if not verdict.upper().startswith("PASS"):
            return False, f"LLM compliance pass failed: {verdict[:200]}"

    return True, ""
