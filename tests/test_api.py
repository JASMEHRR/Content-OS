import pytest
from fastapi.testclient import TestClient

from core.secrets.store import set_secret

TOKEN = "test-token-abcdefghijklmnop"


@pytest.fixture
def client(tmp_platform):
    set_secret("CONTENTOS_API_TOKEN", TOKEN)
    from dashboard.app import app

    with TestClient(app) as c:
        yield c


def auth(token: str = TOKEN) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_api_requires_token(client):
    assert client.get("/api/v1/status").status_code == 401
    assert client.get("/api/v1/status", headers=auth("wrong-token-000000")).status_code == 401
    assert client.get("/api/v1/engines").status_code == 401


def test_status_shape(client):
    r = client.get("/api/v1/status", headers=auth())
    assert r.status_code == 200
    body = r.json()
    assert body["platform"] == "contentos"
    assert {"engines", "render_queue", "approvals"} <= body.keys()


def test_engines_and_404(client):
    r = client.get("/api/v1/engines", headers=auth())
    assert r.status_code == 200
    assert isinstance(r.json(), list)
    assert client.get("/api/v1/engines/nope", headers=auth()).status_code == 404
    assert client.post("/api/v1/engines/nope/run", headers=auth()).status_code == 404


def test_no_publish_capability_in_api_v1():
    """Design boundary: /api/v1 must never grow approve/reject/publish routes."""
    from dashboard.api_v1 import router

    forbidden = ("approve", "reject", "publish")
    for route in router.routes:
        assert not any(word in route.path.lower() for word in forbidden), route.path


def test_ui_routes_serve(client):
    assert client.get("/").status_code == 200
    assert client.get("/settings").status_code == 200


def test_csrf_origin_guard_blocks_foreign_posts(client):
    r = client.post(
        "/settings/credentials",
        data={"key": "EVIL_KEY", "value": "x"},
        headers={"Origin": "http://evil.example"},
    )
    assert r.status_code == 403


def test_settings_credential_save_and_mask(client):
    r = client.post(
        "/settings/credentials",
        data={"key": "GROQ_API_KEY", "value": "gsk_1234567890abcdef"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    page = client.get("/settings").text
    assert "GROQ_API_KEY" in page
    assert "gsk_1234567890abcdef" not in page  # never echoed back
