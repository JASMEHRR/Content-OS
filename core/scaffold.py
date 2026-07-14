"""`contentos new-engine <name>` — scaffold a runnable engine from _template."""

from __future__ import annotations

import shutil
from pathlib import Path

from core.registry import ENGINES_DIR

TEMPLATE_DIR = ENGINES_DIR / "_template"


def new_engine(name: str, engines_dir: Path | None = None) -> Path:
    engines_dir = engines_dir or ENGINES_DIR
    name = name.strip().lower()
    if not name.isidentifier() or name.startswith("_"):
        raise ValueError(
            f"engine name {name!r} must be a lowercase identifier not starting with '_'"
        )
    target = engines_dir / name
    if target.exists():
        raise ValueError(f"engine {name!r} already exists at {target}")
    if not TEMPLATE_DIR.is_dir():
        raise RuntimeError(f"template missing: {TEMPLATE_DIR}")

    shutil.copytree(TEMPLATE_DIR, target)
    for file in target.rglob("*"):
        if file.is_file():
            try:
                content = file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue  # binary asset, nothing to substitute
            if "__NAME__" in content:
                file.write_text(content.replace("__NAME__", name), encoding="utf-8")
    return target
