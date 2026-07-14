"""Gemini provider (generateContent REST API)."""

from __future__ import annotations

import httpx

from core.llm.base import LLMError, LLMProvider
from core.secrets.store import get_secret

MODEL = "gemini-2.0-flash"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


class GeminiProvider(LLMProvider):
    name = "gemini"

    def available(self) -> bool:
        return bool(get_secret("GEMINI_API_KEY"))

    def complete(self, prompt: str, system: str | None = None, max_tokens: int = 1024) -> str:
        key = get_secret("GEMINI_API_KEY")
        if not key:
            raise LLMError("GEMINI_API_KEY not set")
        body: dict = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        try:
            response = httpx.post(
                API_URL, params={"key": key}, json=body, timeout=60,
            )
            response.raise_for_status()
            return response.json()["candidates"][0]["content"]["parts"][0]["text"]
        except httpx.HTTPError as exc:
            raise LLMError(f"gemini request failed: {exc}") from exc
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"gemini returned unexpected payload: {exc}") from exc
