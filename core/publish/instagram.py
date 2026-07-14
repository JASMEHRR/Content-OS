"""Instagram Graph API connector (Reels) - full flow, staged until the Meta
app has instagram_business_content_publish approval.

Real path (when ready): create a media container with upload_type=resumable,
upload bytes to the returned rupload URI (no public video URL needed), poll
container status, then media_publish. 100 API posts per account per rolling
24h (Meta-side limit).

Channel config:
  access_token_env: .env key holding the long-lived user/page access token
  ig_user_id:       the Instagram professional account id
  staged:           force staged mode even when credentialed (default true
                    until the Meta app review is granted)
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

import httpx

from core.publish.base import Connector, PublishError, PublishResult
from core.secrets.store import get_secret

log = logging.getLogger("core.publish.instagram")

GRAPH = "https://graph.facebook.com/v21.0"
RUPLOAD = "https://rupload.facebook.com/ig-api-upload/v21.0"


class InstagramConnector(Connector):
    platform = "instagram"

    def _token(self, channel: dict) -> str | None:
        env_key = channel["config"].get("access_token_env")
        return get_secret(env_key) if env_key else None

    def is_ready(self, channel: dict) -> tuple[bool, str]:
        if channel["config"].get("staged", True):
            return False, "staged: Meta app content-publish approval not granted yet"
        if not self._token(channel):
            return False, "no access token configured"
        if not channel["config"].get("ig_user_id"):
            return False, "no ig_user_id in channel config"
        return True, ""

    def publish(self, media_path: Path, title: str, description: str,
                channel: dict, staged: bool) -> PublishResult:
        caption = f"{title}\n\n{description}".strip()[:2200]
        if staged:
            return PublishResult(
                platform=self.platform, staged=True,
                detail=f"staged: would publish Reel ({media_path.name}) to IG user "
                       f"{channel['config'].get('ig_user_id', '?')} with caption "
                       f"{caption[:60]!r}...",
            )
        token = self._token(channel)
        ig_user = channel["config"]["ig_user_id"]
        try:
            # 1. resumable media container
            r = httpx.post(
                f"{GRAPH}/{ig_user}/media",
                data={"media_type": "REELS", "upload_type": "resumable",
                      "caption": caption, "access_token": token},
                timeout=30,
            )
            r.raise_for_status()
            container_id = r.json()["id"]

            # 2. upload the bytes
            size = media_path.stat().st_size
            with media_path.open("rb") as fh:
                r = httpx.post(
                    f"{RUPLOAD}/{container_id}",
                    headers={"Authorization": f"OAuth {token}",
                             "offset": "0", "file_size": str(size)},
                    content=fh,  # streamed, not loaded into memory
                    timeout=600,
                )
            r.raise_for_status()

            # 3. poll processing
            for _ in range(60):
                r = httpx.get(
                    f"{GRAPH}/{container_id}",
                    params={"fields": "status_code", "access_token": token},
                    timeout=30,
                )
                r.raise_for_status()
                status = r.json().get("status_code")
                if status == "FINISHED":
                    break
                if status == "ERROR":
                    raise PublishError("Instagram container processing failed")
                time.sleep(5)
            else:
                raise PublishError("Instagram container processing timed out")

            # 4. publish
            r = httpx.post(
                f"{GRAPH}/{ig_user}/media_publish",
                data={"creation_id": container_id, "access_token": token},
                timeout=30,
            )
            r.raise_for_status()
            media_id = r.json()["id"]
        except httpx.HTTPError as exc:
            raise PublishError(f"Instagram publish failed: {exc}") from exc
        except (KeyError, ValueError, OSError) as exc:
            raise PublishError(f"Instagram publish failed: {exc}") from exc

        return PublishResult(platform=self.platform, staged=False, remote_id=media_id,
                             detail="Reel published")
