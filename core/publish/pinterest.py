"""Pinterest API v5 connector (video pins) - full flow; trial access hides
pins from the public, which is Pinterest's own staged mode. The `staged`
config flag additionally short-circuits before any API call.

Real path: register media upload -> upload file to returned S3-style params
-> poll media processing -> create pin with media_id + cover image.

Channel config:
  access_token_env: .env key holding the OAuth access token
  board_id:         destination board
  staged:           force staged mode (default true until trial access granted)
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

import httpx

from core.publish.base import Connector, PublishError, PublishResult
from core.secrets.store import get_secret

log = logging.getLogger("core.publish.pinterest")

API = "https://api.pinterest.com/v5"


class PinterestConnector(Connector):
    platform = "pinterest"

    def _token(self, channel: dict) -> str | None:
        env_key = channel["config"].get("access_token_env")
        return get_secret(env_key) if env_key else None

    def is_ready(self, channel: dict) -> tuple[bool, str]:
        if channel["config"].get("staged", True):
            return False, "staged: Pinterest app access not granted yet"
        if not self._token(channel):
            return False, "no access token configured"
        if not channel["config"].get("board_id"):
            return False, "no board_id in channel config"
        return True, ""

    def publish(self, media_path: Path, title: str, description: str,
                channel: dict, staged: bool) -> PublishResult:
        if staged:
            return PublishResult(
                platform=self.platform, staged=True,
                detail=f"staged: would create video pin ({media_path.name}) on board "
                       f"{channel['config'].get('board_id', '?')}",
            )
        token = self._token(channel)
        headers = {"Authorization": f"Bearer {token}"}
        try:
            # 1. register upload
            r = httpx.post(f"{API}/media", headers=headers,
                           json={"media_type": "video"}, timeout=30)
            r.raise_for_status()
            reg = r.json()
            media_id = reg["media_id"]

            # 2. upload file
            with media_path.open("rb") as fh:
                r = httpx.post(
                    reg["upload_url"],
                    data=reg["upload_parameters"],
                    files={"file": (media_path.name, fh, "video/mp4")},
                    timeout=600,
                )
            if r.status_code not in (200, 201, 204):
                raise PublishError(f"Pinterest media upload returned {r.status_code}")

            # 3. poll processing
            for _ in range(60):
                r = httpx.get(f"{API}/media/{media_id}", headers=headers, timeout=30)
                r.raise_for_status()
                status = r.json().get("status")
                if status == "succeeded":
                    break
                if status == "failed":
                    raise PublishError("Pinterest media processing failed")
                time.sleep(5)
            else:
                raise PublishError("Pinterest media processing timed out")

            # 4. create pin
            r = httpx.post(
                f"{API}/pins", headers=headers,
                json={
                    "board_id": channel["config"]["board_id"],
                    "title": title[:100],
                    "description": description[:800],
                    "media_source": {"source_type": "video_id", "media_id": media_id,
                                     "cover_image_key_frame_time": 1000},
                },
                timeout=30,
            )
            r.raise_for_status()
            pin_id = r.json()["id"]
        except httpx.HTTPError as exc:
            raise PublishError(f"Pinterest publish failed: {exc}") from exc
        except (KeyError, ValueError, OSError) as exc:
            raise PublishError(f"Pinterest publish failed: {exc}") from exc

        return PublishResult(
            platform=self.platform, staged=False, remote_id=pin_id,
            remote_url=f"https://www.pinterest.com/pin/{pin_id}/",
            detail="video pin created (hidden from public while app is in trial access)",
        )
