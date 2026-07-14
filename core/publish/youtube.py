"""YouTube connector: multi-channel, one Google Cloud project per channel.

HARD RULE (this build): privacyStatus is forced to "private" - no code path
here can publish publicly.

Channel config:
  client_secret_env: .env key holding the OAuth client secret JSON (per-channel
                     GCP project for quota isolation)
  token_file:        filename under <data_dir>/tokens/ for the refresh token
  uploads_per_day:   per-project daily upload bucket (config, NOT hardcoded;
                     ~100 under the 2026 quota model)
  quota_units_per_day: shared unit pool for non-upload calls (default 10000)

Upload counting lives in the engine-scoped KV (scope "_youtube_quota") keyed
by channel and UTC date, so the scheduler can spread posts under the bucket.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from core.config import get_settings
from core.publish.base import Connector, PublishError, PublishResult
from core.secrets.store import get_secret
from core.store import kv_get, kv_set

log = logging.getLogger("core.publish.youtube")

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
QUOTA_SCOPE = "_youtube_quota"


def _token_path(channel: dict) -> Path:
    token_file = channel["config"].get("token_file", f"youtube_channel_{channel['id']}.json")
    tokens_dir = get_settings().data_dir / "tokens"
    tokens_dir.mkdir(parents=True, exist_ok=True)
    return tokens_dir / token_file


def _uploads_today(channel: dict) -> int:
    key = f"{channel['id']}:{datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
    return kv_get(QUOTA_SCOPE, key, 0)


def _count_upload(channel: dict) -> None:
    key = f"{channel['id']}:{datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
    kv_set(QUOTA_SCOPE, key, kv_get(QUOTA_SCOPE, key, 0) + 1)


def run_oauth_flow(channel: dict) -> None:
    """Interactive browser OAuth for a channel (invoked from Settings).
    Requires the channel's client_secret JSON in .env."""
    secret_env = channel["config"].get("client_secret_env")
    if not secret_env:
        raise PublishError("channel config has no client_secret_env")
    secret_json = get_secret(secret_env)
    if not secret_json:
        raise PublishError(f"no client secret stored under {secret_env}")

    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_config(json.loads(secret_json), SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True)
    _token_path(channel).write_text(creds.to_json(), encoding="utf-8")
    log.info("Stored YouTube OAuth token for channel %s", channel["name"])


def _credentials(channel: dict):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    token_path = _token_path(channel)
    if not token_path.exists():
        return None
    try:
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    except ValueError as exc:
        log.error("Corrupt token file %s: %s", token_path, exc)
        return None
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            token_path.write_text(creds.to_json(), encoding="utf-8")
        except Exception as exc:  # refresh failure = needs re-auth, not a crash
            log.error("YouTube token refresh failed for %s: %s", channel["name"], exc)
            return None
    return creds if creds.valid else None


class YouTubeConnector(Connector):
    platform = "youtube"

    def is_ready(self, channel: dict) -> tuple[bool, str]:
        secret_env = channel["config"].get("client_secret_env")
        if not secret_env or not get_secret(secret_env):
            return False, "no OAuth client secret configured (Settings → add client secret)"
        if _credentials(channel) is None:
            return False, "OAuth not completed or token expired (Settings → connect channel)"
        bucket = int(channel["config"].get("uploads_per_day", 6))
        if _uploads_today(channel) >= bucket:
            return False, f"daily upload bucket exhausted ({bucket}/day)"
        return True, ""

    def publish(self, media_path: Path, title: str, description: str,
                channel: dict, staged: bool) -> PublishResult:
        if staged:
            return PublishResult(
                platform=self.platform, staged=True,
                detail="staged: would upload as PRIVATE video "
                       f"to channel {channel['name']!r}",
            )
        creds = _credentials(channel)
        if creds is None:
            raise PublishError(f"channel {channel['name']} has no valid OAuth token")

        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
        from googleapiclient.http import MediaFileUpload

        body = {
            "snippet": {"title": title[:100], "description": description[:4900]},
            # Hard rule: private, always. Do not parameterize this in this build.
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False},
        }
        try:
            youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
            media = MediaFileUpload(str(media_path), chunksize=1024 * 1024 * 8, resumable=True)
            request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
            response = None
            while response is None:
                _status, response = request.next_chunk()
        except HttpError as exc:
            raise PublishError(f"YouTube upload failed: {exc}") from exc
        except OSError as exc:
            raise PublishError(f"could not read media file {media_path}: {exc}") from exc

        video_id = response.get("id")
        if not video_id:
            raise PublishError(f"YouTube returned no video id: {response}")
        _count_upload(channel)
        return PublishResult(
            platform=self.platform, staged=False, remote_id=video_id,
            remote_url=f"https://www.youtube.com/watch?v={video_id}",
            detail="uploaded as private",
        )
