import pytest

from core.llm import LLMUnavailable, complete
from core.llm.gemini import GeminiProvider
from core.llm.groq import GroqProvider
from core.tts import TTSError, get_tts_provider


def test_tts_provider_selection():
    assert get_tts_provider("edge").name == "edge"
    assert get_tts_provider("kokoro").name == "kokoro"
    with pytest.raises(TTSError):
        get_tts_provider("nonexistent")


def test_kokoro_is_a_clear_slot(tmp_path):
    with pytest.raises(TTSError, match="not installed"):
        get_tts_provider("kokoro").synthesize("hi", "af_heart", tmp_path / "x.mp3")


def test_edge_rejects_empty_text(tmp_path):
    with pytest.raises(TTSError, match="empty"):
        get_tts_provider("edge").synthesize("   ", "en-US-ChristopherNeural", tmp_path / "x.mp3")


def test_llm_providers_unavailable_without_keys(tmp_platform):
    assert GroqProvider().available() is False
    assert GeminiProvider().available() is False


def test_ladder_raises_llm_unavailable(tmp_platform):
    # no keys, no ollama server on this machine
    with pytest.raises(LLMUnavailable, match="not configured"):
        complete("say hi", ladder=("groq", "gemini"))


def test_ladder_uses_available_provider(tmp_platform, monkeypatch):
    from core.llm import base

    class Fake(base.LLMProvider):
        name = "fake"

        def available(self):
            return True

        def complete(self, prompt, system=None, max_tokens=1024):
            return f"echo: {prompt}"

    monkeypatch.setattr(base, "_make_provider", lambda name: Fake())
    assert complete("hi", ladder=("fake",)) == "echo: hi"
