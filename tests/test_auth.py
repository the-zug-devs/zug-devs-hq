"""Dual-auth tests: Entra principal OR API key on /api/wealth/*,
plus production docs gating. Decided 2026-12-25."""

import base64
import json
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app, create_app
from app.modules.wealth.routes import get_session

client = TestClient(app)
_CLAIMS = {"auth_typ": "aad", "claims": [
    {"typ": "oid", "val": "test-oid-123"},
    {"typ": "name", "val": "Alex Example"},
    {"typ": "preferred_username", "val": "alex@example.com"},
]}
PRINCIPAL = {"X-MS-CLIENT-PRINCIPAL": base64.b64encode(
    json.dumps(_CLAIMS).encode()).decode()}
KEY = {"X-API-Key": "test-key"}
EVENT = {"metric_key": "language_practice_1w",
         "occurred_at": "2026-12-20T12:00:00Z", "source": "app"}


@pytest.fixture
def session():
    s = MagicMock()
    s.execute.return_value.mappings.return_value.all.return_value = []
    s.scalars.return_value.all.return_value = []
    s.scalar.return_value = MagicMock(id=7)
    app.dependency_overrides[get_session] = lambda: s
    yield s
    app.dependency_overrides.clear()


def test_wealth_get_with_api_key(session, monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    monkeypatch.delenv("ZUG_TRUST_EASY_AUTH_HEADERS", raising=False)
    assert client.get("/api/wealth/metrics", headers=KEY).status_code == 200
    r = client.get("/api/wealth/metrics/language_practice_1w/history", headers=KEY)
    assert r.status_code == 200


def test_wealth_get_with_principal_and_trust_flag(session, monkeypatch):
    monkeypatch.delenv("ZUG_DEVS_AGENT_API_KEY", raising=False)
    monkeypatch.setenv("ZUG_TRUST_EASY_AUTH_HEADERS", "true")
    r = client.get("/api/wealth/metrics", headers=PRINCIPAL)
    assert r.status_code == 200


def test_wealth_get_with_neither_is_401(session, monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    monkeypatch.setenv("ZUG_TRUST_EASY_AUTH_HEADERS", "true")
    assert client.get("/api/wealth/metrics").status_code == 401
    bad = client.get("/api/wealth/metrics", headers={"X-API-Key": "wrong"})
    assert bad.status_code == 401


def test_wealth_get_principal_ignored_without_trust_flag(session, monkeypatch):
    # Spoofed principal header must not authenticate outside ACA.
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    monkeypatch.delenv("ZUG_TRUST_EASY_AUTH_HEADERS", raising=False)
    r = client.get("/api/wealth/metrics", headers=PRINCIPAL)
    assert r.status_code == 401


def test_wealth_write_dual_auth(session, monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    monkeypatch.setenv("ZUG_TRUST_EASY_AUTH_HEADERS", "true")
    assert client.post("/api/wealth/events", json=EVENT,
                       headers=KEY).status_code == 202
    assert client.post("/api/wealth/events", json=EVENT,
                       headers=PRINCIPAL).status_code == 202
    assert client.post("/api/wealth/events", json=EVENT).status_code == 401


def test_wealth_write_fail_closed_without_key_or_principal(session, monkeypatch):
    monkeypatch.delenv("ZUG_DEVS_AGENT_API_KEY", raising=False)
    monkeypatch.delenv("ZUG_TRUST_EASY_AUTH_HEADERS", raising=False)
    assert client.post("/api/wealth/events", json=EVENT).status_code == 503
    # A spoofed principal does not rescue it without the trust flag.
    r = client.post("/api/wealth/events", json=EVENT, headers=PRINCIPAL)
    assert r.status_code == 503


def test_docs_disabled_in_production(monkeypatch):
    monkeypatch.setenv("ZUG_ENV", "production")
    prod = TestClient(create_app())
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert prod.get(path).status_code == 404, path
    assert prod.get("/api/health").status_code == 200


def test_docs_enabled_in_dev(monkeypatch):
    monkeypatch.delenv("ZUG_ENV", raising=False)
    dev = TestClient(create_app())
    assert dev.get("/docs").status_code == 200
    assert dev.get("/openapi.json").status_code == 200
