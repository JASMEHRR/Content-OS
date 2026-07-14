"""Engine discovery and loading.

Engines are self-contained packages under engines/<name>/ declared by an
engine.toml manifest. Discovery never imports engine code; loading does,
and any import/instantiation failure is reported as a broken engine rather
than crashing the platform.
"""

from __future__ import annotations

import importlib
import logging
import tomllib
from dataclasses import dataclass
from pathlib import Path

from core import CORE_API_VERSION
from core.api import Engine
from core.config import REPO_ROOT
from core.store import get_engine_state

log = logging.getLogger("core.registry")

ENGINES_DIR = REPO_ROOT / "engines"


@dataclass
class EngineManifest:
    name: str
    version: str
    core_api: str
    module: str
    class_name: str
    path: Path
    error: str | None = None

    @property
    def compatible(self) -> bool:
        return self.core_api == CORE_API_VERSION


def discover_engines(engines_dir: Path | None = None) -> list[EngineManifest]:
    """Read every engines/*/engine.toml. Malformed manifests yield an
    EngineManifest with .error set instead of raising."""
    engines_dir = engines_dir or ENGINES_DIR
    manifests: list[EngineManifest] = []
    if not engines_dir.is_dir():
        return manifests
    for child in sorted(engines_dir.iterdir()):
        if not child.is_dir() or child.name.startswith("_"):
            continue
        manifest_file = child / "engine.toml"
        if not manifest_file.is_file():
            continue
        try:
            data = tomllib.loads(manifest_file.read_text(encoding="utf-8"))
            eng = data["engine"]
            manifests.append(
                EngineManifest(
                    name=eng["name"],
                    version=eng["version"],
                    core_api=eng["core_api"],
                    module=eng["module"],
                    class_name=eng["class"],
                    path=child,
                )
            )
        except (OSError, tomllib.TOMLDecodeError, KeyError) as exc:
            log.error("Bad manifest %s: %s", manifest_file, exc)
            manifests.append(
                EngineManifest(
                    name=child.name,
                    version="?",
                    core_api="?",
                    module="",
                    class_name="",
                    path=child,
                    error=f"manifest error: {exc}",
                )
            )
    return manifests


def load_engine(manifest: EngineManifest) -> Engine:
    """Import and instantiate the engine class. Raises RuntimeError on failure."""
    if manifest.error:
        raise RuntimeError(manifest.error)
    if not manifest.compatible:
        raise RuntimeError(
            f"{manifest.name} targets core API {manifest.core_api}, "
            f"platform provides {CORE_API_VERSION}"
        )
    try:
        module = importlib.import_module(manifest.module)
        cls = getattr(module, manifest.class_name)
        instance = cls()
    except Exception as exc:  # engine code is third-party to the platform
        raise RuntimeError(f"failed to load engine {manifest.name}: {exc}") from exc
    if not isinstance(instance, Engine):
        raise RuntimeError(f"{manifest.name}: {manifest.class_name} is not a core.api.Engine")
    return instance


def engine_summaries() -> list[dict]:
    """Manifest + runtime state for every discovered engine (dashboard/API)."""
    out = []
    for m in discover_engines():
        state = get_engine_state(m.name)
        out.append(
            {
                "name": m.name,
                "version": m.version,
                "core_api": m.core_api,
                "compatible": m.compatible,
                "error": m.error,
                "enabled": state["enabled"],
                "status": state["status"],
                "last_run_at": state["last_run_at"],
            }
        )
    return out
