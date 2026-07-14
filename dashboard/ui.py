"""Dashboard UI routes (localhost, single user)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from core import CORE_API_VERSION, CORE_VERSION
from core.queue import list_jobs, queue_summary
from core.registry import engine_summaries
from core.secrets.store import is_secret_key, list_secrets_masked, set_secret
from core.store import set_engine_state

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


@router.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request,
        "home.html",
        {
            "engines": engine_summaries(),
            "queue": queue_summary(),
            "active_jobs": list_jobs(status="running", limit=10)
            + list_jobs(status="pending", limit=10),
            "core_version": CORE_VERSION,
            "core_api_version": CORE_API_VERSION,
            "page": "home",
        },
    )


@router.get("/settings")
def settings_page(request: Request, saved: str = ""):
    return templates.TemplateResponse(
        request,
        "settings.html",
        {
            "secrets": list_secrets_masked(),
            "engines": engine_summaries(),
            "core_version": CORE_VERSION,
            "core_api_version": CORE_API_VERSION,
            "page": "settings",
            "saved": saved,
        },
    )


@router.post("/settings/credentials")
def save_credential(key: str = Form(...), value: str = Form(...)):
    key = key.strip().upper()
    if not is_secret_key(key):
        # CONTENTOS_* config belongs in .env directly, not the credential form
        return RedirectResponse("/settings?saved=rejected", status_code=303)
    try:
        set_secret(key, value.strip())
    except ValueError:
        return RedirectResponse("/settings?saved=invalid", status_code=303)
    return RedirectResponse("/settings?saved=ok", status_code=303)


@router.post("/engines/{name}/toggle")
def toggle_engine(name: str, enabled: str = Form(...)):
    set_engine_state(name, enabled=(enabled == "on"))
    return RedirectResponse("/", status_code=303)
