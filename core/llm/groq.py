"""Groq provider (OpenAI-compatible chat completions API)."""

from __future__ import annotations

import httpx

from core.llm.base import LLMError, LLMProvider
from core.secrets.store import get_secret

API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "llama-3.3-70b-versatile"


class GroqProvider(LLMProvider):
    name = "groq"

    def available(self) -> bool:
        return bool(get_secret("GROQ_API_KEY"))

    def complete(self, prompt: str, system: str | None = None, max_tokens: int = 1024) -> str:
        key = get_secret("GROQ_API_KEY")
        if not key:
            raise LLMError("GROQ_API_KEY not set")
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        try:
            response = httpx.post(
                API_URL,
                headers={"Authorization": f"Bearer {key}"},
                json={"model": MODEL, "messages": messages, "max_tokens": max_tokens},
                timeout=60,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except httpx.HTTPError as exc:
            raise LLMError(f"groq request failed: {exc}") from exc
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"groq returned unexpected payload: {exc}") from exc
