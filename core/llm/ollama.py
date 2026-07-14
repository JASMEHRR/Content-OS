"""Ollama provider (local server; optional, not installed on this machine)."""

from __future__ import annotations

import httpx

from core.llm.base import LLMError, LLMProvider

BASE_URL = "http://127.0.0.1:11434"
MODEL = "llama3.2"


class OllamaProvider(LLMProvider):
    name = "ollama"

    def available(self) -> bool:
        try:
            return httpx.get(f"{BASE_URL}/api/tags", timeout=2).status_code == 200
        except httpx.HTTPError:
            return False

    def complete(self, prompt: str, system: str | None = None, max_tokens: int = 1024) -> str:
        try:
            response = httpx.post(
                f"{BASE_URL}/api/generate",
                json={
                    "model": MODEL, "prompt": prompt, "system": system or "",
                    "stream": False, "options": {"num_predict": max_tokens},
                },
                timeout=300,
            )
            response.raise_for_status()
            return response.json()["response"]
        except httpx.HTTPError as exc:
            raise LLMError(f"ollama request failed: {exc}") from exc
        except (KeyError, ValueError) as exc:
            raise LLMError(f"ollama returned unexpected payload: {exc}") from exc
