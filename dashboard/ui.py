"""Dashboard UI routes (localhost, single user).

This module is the ONLY surface with approve/reject actions - /api/v1 has
none by design.
"""

from __future__ import annotations

import threading
from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from core import CORE_API_VERSION, CORE_VERSION
from core.approvals import (
    approve,
    approvals_summary,
    get_approval,
    list_approvals,
    reject,
    unblock,
)
from core.creators import add_creator, list_creators, update_creator
from core.publish.calendar import next_slot_utc_iso
from core.publish.channels import add_channel, get_channel, list_channels, update_channel
from core.publish.gate import channel_readiness, run_channel_oauth
from core.queue import list_jobs, queue_summary
from core.registry import engine_summaries
from core.secrets.store import is_secret_key, list_secrets_masked, set_secret
from core.store import set_engine_state

from core.registry import ENGINES_DIR, discover_engines

router = APIRouter()
# Second search path lets engines contribute panel templates:
# engines/<name>/panel.html is rendered inside the dashboard shell.
templates = Jinja2Templates(
    directory=[str(Path(__file__).parent / "templates"), str(ENGINES_DIR)]
)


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
            "channels": [
                {**c, "readiness": channel_readiness(c)} for c in list_channels()
            ],
            "creators": list_creators(),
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


# ---------- per-engine pages ----------

@router.get("/engines/{name}")
def engine_page(request: Request, name: str):
    manifest = next((m for m in discover_engines() if m.name == name), None)
    if manifest is None:
        raise HTTPException(status_code=404)
    from core.store import get_engine_state

    panel_template = None
    panel_context = {}
    if (manifest.path / "panel.html").is_file():
        panel_template = f"{name}/panel.html"
    if (manifest.path / "panel.py").is_file():
        import importlib

        try:
            panel_mod = importlib.import_module(f"engines.{name}.panel")
            if hasattr(panel_mod, "get_panel_context"):
                panel_context = panel_mod.get_panel_context()
        except Exception:
            import logging

            logging.getLogger("dashboard").exception("panel context failed for %s", name)
    engine_jobs = [j for j in list_jobs(limit=200) if j.engine == name][:15]
    engine_approvals = [a for a in list_approvals(limit=200) if a["engine"] == name][:15]
    return templates.TemplateResponse(
        request,
        "engine.html",
        {
            "manifest": manifest,
            "state": get_engine_state(name),
            "jobs": engine_jobs,
            "approvals": engine_approvals,
            "panel_template": panel_template,
            "panel": panel_context,
            "core_version": CORE_VERSION,
            "core_api_version": CORE_API_VERSION,
            "page": "home",
        },
    )


@router.post("/engines/{name}/panel-action")
async def engine_panel_action(request: Request, name: str):
    """Generic engine panel action: forwards the form to the engine's
    panel.py handle_action(form_dict). Engines stay UI-framework-free."""
    manifest = next((m for m in discover_engines() if m.name == name), None)
    if manifest is None or not (manifest.path / "panel.py").is_file():
        raise HTTPException(status_code=404)
    import importlib

    panel_mod = importlib.import_module(f"engines.{name}.panel")
    if not hasattr(panel_mod, "handle_action"):
        raise HTTPException(status_code=404)
    form = dict(await request.form())
    try:
        panel_mod.handle_action(form)
    except ValueError as exc:
        import logging

        logging.getLogger("dashboard").warning("panel action rejected for %s: %s", name, exc)
    return RedirectResponse(f"/engines/{name}", status_code=303)


@router.post("/engines/{name}/run-ui")
def engine_run_ui(name: str):
    from core.runner import request_engine_run

    try:
        request_engine_run(name)
    except ValueError:
        raise HTTPException(status_code=404)
    return RedirectResponse(f"/engines/{name}", status_code=303)


# ---------- approval queue (the only approve/reject surface) ----------

@router.get("/approvals")
def approvals_page(request: Request):
    channels = {c["id"]: c for c in list_channels()}
    return templates.TemplateResponse(
        request,
        "approvals.html",
        {
            "summary": approvals_summary(),
            "pending": list_approvals(status="pending"),
            "blocked": list_approvals(status="blocked"),
            "recent": (list_approvals(status="published", limit=10)
                       + list_approvals(status="publish_failed", limit=10)),
            "channels": channels,
            "core_version": CORE_VERSION,
            "core_api_version": CORE_API_VERSION,
            "page": "approvals",
        },
    )


@router.get("/approvals/{approval_id}/media")
def approval_media(approval_id: int):
    item = get_approval(approval_id)
    if item is None or not Path(item["media_path"]).exists():
        raise HTTPException(status_code=404)
    return FileResponse(item["media_path"])


@router.post("/approvals/{approval_id}/approve")
def approve_item(approval_id: int):
    item = get_approval(approval_id)
    if item is None:
        raise HTTPException(status_code=404)
    publish_after = None
    if item["channel_id"]:
        channel = get_channel(item["channel_id"])
        if channel:
            publish_after = next_slot_utc_iso(channel)
    approve(approval_id, publish_after=publish_after)
    return RedirectResponse("/approvals", status_code=303)


@router.post("/approvals/{approval_id}/reject")
def reject_item(approval_id: int):
    reject(approval_id)
    return RedirectResponse("/approvals", status_code=303)


@router.post("/approvals/{approval_id}/unblock")
def unblock_item(approval_id: int):
    unblock(approval_id)
    return RedirectResponse("/approvals", status_code=303)


# ---------- channels & creators (Settings) ----------

@router.post("/channels/add")
def channel_add(name: str = Form(...), platform: str = Form(...)):
    try:
        add_channel(name, platform)
    except ValueError:
        return RedirectResponse("/settings?saved=invalid", status_code=303)
    return RedirectResponse("/settings", status_code=303)


@router.post("/channels/{channel_id}/toggle")
def channel_toggle(channel_id: int, enabled: str = Form(...)):
    update_channel(channel_id, enabled=(enabled == "on"))
    return RedirectResponse("/settings", status_code=303)


@router.post("/channels/{channel_id}/connect")
def channel_connect(channel_id: int):
    """Kick off the interactive OAuth flow in a thread (browser pops up)."""
    channel = get_channel(channel_id)
    if channel is None:
        raise HTTPException(status_code=404)
    from core.secrets.store import get_secret

    secret_env = channel["config"].get("client_secret_env")
    if not secret_env or not get_secret(secret_env):
        return RedirectResponse("/settings?saved=no_secret", status_code=303)

    def _run():
        try:
            run_channel_oauth(channel)
        except Exception:
            import logging

            logging.getLogger("dashboard").exception(
                "OAuth flow failed for channel %s", channel["name"]
            )

    threading.Thread(target=_run, daemon=True).start()
    return RedirectResponse("/settings?saved=oauth", status_code=303)


@router.post("/creators/add")
def creator_add(handle: str = Form(...), platform: str = Form(""),
                permission_status: str = Form("none"), notes: str = Form("")):
    try:
        add_creator(handle, platform, permission_status, notes)
    except ValueError:
        return RedirectResponse("/settings?saved=invalid", status_code=303)
    return RedirectResponse("/settings", status_code=303)


@router.post("/creators/{creator_id}/permission")
def creator_permission(creator_id: int, permission_status: str = Form(...)):
    try:
        update_creator(creator_id, permission_status=permission_status)
    except ValueError:
        return RedirectResponse("/settings?saved=invalid", status_code=303)
    return RedirectResponse("/settings", status_code=303)
