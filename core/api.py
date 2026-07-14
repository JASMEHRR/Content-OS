"""The versioned engine-facing API surface.

THIS IS THE ONLY MODULE ENGINES MAY IMPORT (enforced by tests/test_isolation.py).
Everything an engine needs from the platform is exposed or re-exported here.
Breaking changes to this surface bump CORE_API_VERSION; the compatibility
matrix (tests/test_compat_matrix.py) runs every engine's smoke test against it.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core import CORE_API_VERSION as CORE_API_VERSION  # re-export
from core.config import get_settings
from core.llm import LLMError, LLMUnavailable
from core.llm import complete as llm_complete
from core.media import (
    FFmpegError,
    build_ass,
    burn_captions,
    extract_thumbnail,
    mux_narration,
    probe,
    reframe_9_16,
    run_ffmpeg,
    trim,
)
from core.approvals import submit_approval
from core.creators import add_creator, get_creator_by_handle
from core.publish.channels import get_channel_by_name
from core.media.captions import Word
from core.queue import get_job, submit_job
from core.store import kv_delete, kv_get, kv_set
from core.transcribe import transcribe_words
from core.tts import TTSError, get_tts_provider

__all__ = [
    "CORE_API_VERSION",
    "Engine",
    "JobContext",
    "EngineKV",
    "make_job_context",
    # media
    "FFmpegError", "probe", "trim", "reframe_9_16", "extract_thumbnail",
    "mux_narration", "build_ass", "burn_captions", "Word", "run_ffmpeg",
    # AI services
    "transcribe_words", "get_tts_provider", "TTSError",
    "llm_complete", "LLMError", "LLMUnavailable",
    # publishing side (submission only — publishing itself is gate-internal)
    "get_creator_by_handle", "get_channel_by_name", "add_creator",
]


@dataclass
class EngineKV:
    """Engine-scoped persistent key/value state (JSON values)."""

    engine_name: str

    def get(self, key: str, default: Any = None) -> Any:
        return kv_get(self.engine_name, key, default)

    def set(self, key: str, value: Any) -> None:
        kv_set(self.engine_name, key, value)

    def delete(self, key: str) -> None:
        kv_delete(self.engine_name, key)


@dataclass
class JobContext:
    """Handed to an engine for every run/smoke test.

    Grows with core: Phase 2 adds queue/media/tts/llm accessors, Phase 3 adds
    approval-queue submission and the creator registry. Engines only ever
    receive capabilities through this object - never by importing core internals.
    """

    engine_name: str
    work_dir: Path
    logger: logging.Logger
    current_job_id: int | None = None
    params: dict = field(default_factory=dict)
    kv: EngineKV = field(init=False)

    def __post_init__(self) -> None:
        self.kv = EngineKV(self.engine_name)

    def submit_job(self, kind: str, payload: dict[str, Any], priority: int = 50) -> int:
        """Queue a job under this engine's name (per-engine quotas apply)."""
        return submit_job(self.engine_name, kind, payload, priority)

    def job_status(self, job_id: int) -> dict | None:
        job = get_job(job_id)
        if job is None:
            return None
        return {"id": job.id, "status": job.status, "progress": job.progress,
                "error": job.error, "result": job.result}

    def report_progress(self, fraction: float) -> None:
        """Report progress of the currently running job (no-op outside a job)."""
        if self.current_job_id is not None:
            from core.queue import set_progress

            set_progress(self.current_job_id, fraction)

    def submit_for_approval(self, title: str, media_path: Path | str,
                            channel_id: int | None = None,
                            creator_id: int | None = None,
                            description: str = "",
                            thumbnail_path: Path | str | None = None,
                            metadata: dict | None = None) -> int:
        """Hand finished content to the approval queue. This is the ONLY way
        engine output moves toward publishing; the human approves in the
        dashboard, the gate publishes."""
        return submit_approval(
            self.engine_name, title, media_path,
            channel_id=channel_id, creator_id=creator_id,
            description=description, thumbnail_path=thumbnail_path,
            metadata=metadata,
        )


class Engine(ABC):
    """Base class every engine implements (see docs/ENGINE_API.md)."""

    name: str
    version: str

    @abstractmethod
    def run(self, ctx: JobContext) -> None:
        """Execute one production run of the engine's pipeline."""

    @abstractmethod
    def smoke_test(self, ctx: JobContext) -> None:
        """Fast self-check exercising the engine's core path.

        Must not publish, must not require credentials, must raise on failure.
        Run by the compatibility matrix whenever core changes.
        """


def make_job_context(engine_name: str) -> JobContext:
    settings = get_settings()
    work_dir = settings.jobs_dir / engine_name
    work_dir.mkdir(parents=True, exist_ok=True)
    return JobContext(
        engine_name=engine_name,
        work_dir=work_dir,
        logger=logging.getLogger(f"engine.{engine_name}"),
    )
