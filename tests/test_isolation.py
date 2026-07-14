"""Mechanical enforcement of the two architecture boundaries:

1. Engine isolation: engine code may import ONLY core.api from the platform,
   and never another engine.
2. Publish gating: connector modules may be imported ONLY by the publish gate
   (core/publish/gate.py). This makes "the approval queue gates all publishing
   paths" provable rather than aspirational.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ENGINES_DIR = REPO / "engines"

CONNECTOR_PREFIX = "core.publish."
# Non-connector publish modules; the connectors themselves (youtube, instagram,
# pinterest, tiktok) are exactly what must stay behind the gate.
CONNECTOR_ALLOWED = {
    "core.publish.base",
    "core.publish.gate",
    "core.publish.calendar",
    "core.publish.channels",
    "core.publish.publisher",
}
ALLOWED_CONNECTOR_IMPORTERS = {
    REPO / "core" / "publish" / "gate.py",
    REPO / "core" / "publish" / "__init__.py",
}


def _imports_of(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:  # relative import, stays inside its own package
                continue
            module = node.module or ""
            # `from core import api` counts as importing core.api
            if module == "core":
                found.extend(f"core.{alias.name}" for alias in node.names)
            else:
                found.append(module)
    return found


def _engine_py_files() -> list[tuple[str, Path]]:
    out = []
    if not ENGINES_DIR.is_dir():
        return out
    for engine_dir in ENGINES_DIR.iterdir():
        if not engine_dir.is_dir() or engine_dir.name.startswith("_"):
            continue
        for py in engine_dir.rglob("*.py"):
            out.append((engine_dir.name, py))
    return out


def test_engines_never_import_other_engines():
    violations = []
    for engine_name, py in _engine_py_files():
        for imp in _imports_of(py):
            if imp == "engines" or (
                imp.startswith("engines.") and not imp.startswith(f"engines.{engine_name}")
            ):
                violations.append(f"{py}: imports {imp}")
    assert not violations, "Cross-engine imports found:\n" + "\n".join(violations)


def test_engines_only_import_core_api():
    violations = []
    for _, py in _engine_py_files():
        for imp in _imports_of(py):
            if imp == "core" or (
                imp.startswith("core.") and imp != "core.api" and not imp.startswith("core.api.")
            ):
                violations.append(f"{py}: imports {imp} (only core.api is allowed)")
    assert not violations, "Engines importing core internals:\n" + "\n".join(violations)


def test_only_the_gate_imports_connectors():
    violations = []
    for py in REPO.rglob("*.py"):
        rel = py.relative_to(REPO)
        parts = rel.parts
        if parts[0] in {".venv", "tests", "build"} or "__pycache__" in parts:
            continue
        if py in ALLOWED_CONNECTOR_IMPORTERS:
            continue
        for imp in _imports_of(py):
            if imp.startswith(CONNECTOR_PREFIX) and imp not in CONNECTOR_ALLOWED:
                violations.append(f"{rel}: imports connector {imp}")
    assert not violations, (
        "Connector modules imported outside the publish gate:\n" + "\n".join(violations)
    )
