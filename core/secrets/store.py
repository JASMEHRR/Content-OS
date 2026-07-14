"""Credential store backed by the repo-root .env file (gitignored).

Rules:
- Secrets are written/read here and via the Settings UI only.
- Secret values are NEVER logged: SecretScrubFilter (installed by the logging
  setup) replaces any known secret value appearing in a log record.
- list_secrets_masked never returns full values.

Platform config keys (CONTENTOS_*) other than CONTENTOS_API_TOKEN are plain
settings, not secrets; everything else in .env is treated as a secret.
"""

from __future__ import annotations

import logging
import secrets as pysecrets

from dotenv import dotenv_values, set_key, unset_key

from core.config import ENV_FILE

_NON_SECRET_PREFIX = "CONTENTOS_"
_ALWAYS_SECRET = {"CONTENTOS_API_TOKEN"}


def _ensure_env_file() -> None:
    if not ENV_FILE.exists():
        ENV_FILE.write_text("", encoding="utf-8")


def _all_entries() -> dict[str, str]:
    if not ENV_FILE.exists():
        return {}
    return {k: v for k, v in dotenv_values(ENV_FILE).items() if v}


def is_secret_key(key: str) -> bool:
    return key in _ALWAYS_SECRET or not key.startswith(_NON_SECRET_PREFIX)


def get_secret(key: str) -> str | None:
    return _all_entries().get(key)


def set_secret(key: str, value: str) -> None:
    if not key or not key.replace("_", "").isalnum():
        raise ValueError(f"Invalid credential key: {key!r}")
    # .env is line-oriented: control characters in a value would let one
    # credential inject or corrupt other entries.
    if any(ord(c) < 32 for c in value):
        raise ValueError("credential values must not contain newlines or control characters")
    _ensure_env_file()
    set_key(ENV_FILE, key, value, quote_mode="never")


def delete_secret(key: str) -> None:
    if ENV_FILE.exists():
        unset_key(ENV_FILE, key)


def _mask(value: str) -> str:
    if len(value) <= 6:
        return "•" * 8
    return value[:3] + "•" * 8 + value[-2:]


def list_secrets_masked() -> dict[str, str]:
    """All stored credential keys with masked values, for the Settings UI."""
    return {k: _mask(v) for k, v in _all_entries().items() if is_secret_key(k)}


def secret_values() -> list[str]:
    """Current secret values, for the log scrubber. Never expose elsewhere."""
    return [v for k, v in _all_entries().items() if is_secret_key(k) and len(v) >= 6]


def ensure_api_token() -> str:
    """Return the Jarvis API token, generating and persisting one if unset."""
    token = get_secret("CONTENTOS_API_TOKEN")
    if not token:
        token = pysecrets.token_urlsafe(32)
        set_secret("CONTENTOS_API_TOKEN", token)
    return token


class SecretScrubFilter(logging.Filter):
    """Replaces any known secret value found in log messages with ***."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        scrubbed = message
        for value in secret_values():
            if value in scrubbed:
                scrubbed = scrubbed.replace(value, "***")
        if scrubbed != message:
            record.msg = scrubbed
            record.args = ()
        return True


def install_scrubber() -> None:
    root = logging.getLogger()
    if not any(isinstance(f, SecretScrubFilter) for f in root.filters):
        root.addFilter(SecretScrubFilter())
    for handler in root.handlers:
        if not any(isinstance(f, SecretScrubFilter) for f in handler.filters):
            handler.addFilter(SecretScrubFilter())
