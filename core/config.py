"""Platform configuration.

Settings load from the repo-root .env file (gitignored) with the CONTENTOS_ prefix.
The Settings UI and core.secrets manage that file; this module only reads it.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_prefix="CONTENTOS_",
        extra="ignore",
    )

    data_dir: Path = Path(r"X:\ContentOS-Data")
    host: str = "127.0.0.1"
    port: int = 8317
    api_token: str = ""
    log_level: str = "INFO"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "contentos.db"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def media_dir(self) -> Path:
        return self.data_dir / "media"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.logs_dir, self.jobs_dir, self.media_dir):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reload_settings() -> Settings:
    """Clear the cache and re-read .env (used after Settings UI writes)."""
    get_settings.cache_clear()
    return get_settings()
