"""LLM provider ladder: Groq -> Gemini -> Ollama, behind one interface.

All providers are plain httpx REST calls (no per-vendor SDKs; see DECISIONS
D5). A provider without its key/server reports unavailable and the ladder
moves on. With no provider available, complete() raises LLMUnavailable -
callers decide whether an LLM step is optional (skip) or required (fail the
job with a clear message).

Per-engine assignment: an engine's config may name `llm_providers = [...]`
to reorder/restrict its ladder; default is the full ladder.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

log = logging.getLogger("core.llm")

DEFAULT_LADDER = ("groq", "gemini", "ollama")


class LLMError(RuntimeError):
    """A provider call failed (network, HTTP, bad response)."""


class LLMUnavailable(LLMError):
    """No provider in the ladder could serve the request."""


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def available(self) -> bool:
        """Cheap check: is this provider configured (key present / server up)?"""

    @abstractmethod
    def complete(self, prompt: str, system: str | None = None,
                 max_tokens: int = 1024) -> str: ...


def _make_provider(name: str) -> LLMProvider:
    if name == "groq":
        from core.llm.groq import GroqProvider

        return GroqProvider()
    if name == "gemini":
        from core.llm.gemini import GeminiProvider

        return GeminiProvider()
    if name == "ollama":
        from core.llm.ollama import OllamaProvider

        return OllamaProvider()
    raise LLMError(f"unknown LLM provider {name!r}")


def complete(prompt: str, system: str | None = None, max_tokens: int = 1024,
             ladder: tuple[str, ...] = DEFAULT_LADDER) -> str:
    """Run the prompt through the first working provider in the ladder."""
    errors: list[str] = []
    for name in ladder:
        provider = _make_provider(name)
        if not provider.available():
            errors.append(f"{name}: not configured")
            continue
        try:
            return provider.complete(prompt, system=system, max_tokens=max_tokens)
        except LLMError as exc:
            log.warning("LLM provider %s failed, trying next: %s", name, exc)
            errors.append(f"{name}: {exc}")
    raise LLMUnavailable("no LLM provider succeeded — " + "; ".join(errors))
