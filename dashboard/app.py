"""Content OS dashboard: UI + /api/v1 (Jarvis) on one localhost server."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from core import CORE_VERSION
from core.config import get_settings
from core.publish.publisher import Publisher
from core.queue import QueueWorker
from core.secrets.store import ensure_api_token, install_scrubber
from core.store import init_db
from dashboard.api_v1 import router as api_v1_router
from dashboard.ui import router as ui_router

log = logging.getLogger("dashboard")

STATIC_DIR = Path(__file__).parent / "static"

_ALLOWED_ORIGINS = None  # computed at startup from settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_dirs()
    logging.basicConfig(level=settings.log_level)
    install_scrubber()
    init_db()
    ensure_api_token()
    global _ALLOWED_ORIGINS
    _ALLOWED_ORIGINS = {
        f"http://{settings.host}:{settings.port}",
        f"http://localhost:{settings.port}",
        f"http://127.0.0.1:{settings.port}",
    }
    from core.runner import register_engine_runner

    register_engine_runner()
    worker = QueueWorker()
    worker.start()
    publisher = Publisher()
    publisher.start()
    log.info("Content OS %s dashboard up on %s:%s", CORE_VERSION, settings.host, settings.port)
    yield
    publisher.stop()
    worker.stop()


app = FastAPI(title="Content OS", version=CORE_VERSION, lifespan=lifespan)


@app.middleware("http")
async def csrf_origin_guard(request: Request, call_next):
    """Reject state-changing UI requests from foreign origins.

    The dashboard binds to localhost, but any webpage the browser visits can
    still POST to localhost - this blocks that. /api/v1 is exempt (it has
    bearer-token auth instead).
    """
    if request.method in ("POST", "PUT", "DELETE", "PATCH") and not request.url.path.startswith(
        "/api/"
    ):
        origin = request.headers.get("origin")
        if origin and _ALLOWED_ORIGINS is not None and origin not in _ALLOWED_ORIGINS:
            return JSONResponse({"detail": "cross-origin request rejected"}, status_code=403)
    return await call_next(request)


app.include_router(api_v1_router)
app.include_router(ui_router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
