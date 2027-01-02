"""app_user identity: principal upsert, API-key owner attribution,
per-user filtering of the raw layer. Approved 2026-12-26."""

import base64
import json
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.auth import AuthContext, parse_principal, resolve_user
from app.main import app
from app.models import AppUser
from app.modules.wealth.routes import get_session

client = TestClient(app)
KEY = {"X-API-Key": "test-key"}


class FakeSession:
    """Minimal session: scalar returns the queued user (or None),
    add/flush assign ids like Postgres would."""

    def __init__(self, existing=None):
        self.existing = existing
        self.added = []
        self.scalars_calls = []
        self.execute_calls = []

    def scalar(self, stmt):
        return self.existing

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        for i, obj in enumerate(self.added, start=1):
            if getattr(obj, "id", None) is None:
                obj.id = i

    def scalars(self, stmt):
        self.scalars_calls.append(stmt)
        return MagicMock(all=lambda: [])

    def execute(self, stmt):
        self.execute_calls.append(stmt)

    def commit(self):
        pass


def _principal_header(claims):
    payload = {"auth_typ": "aad",
               "claims": [{"typ": k, "val": v} for k, v in claims.items()]}
    return base64.b64encode(json.dumps(payload).encode()).decode()


def test_parse_principal_claims():
    auth = parse_principal(_principal_header({
        "oid": "oid-1", "name": "Alex E",
        "preferred_username": "m@example.com",
        "picture": "https://example.com/a.png"}))
    assert auth.entra_oid == "oid-1"
    assert auth.display_name == "Alex E"
    assert auth.email == "m@example.com"
    assert auth.avatar_url == "https://example.com/a.png"


def test_parse_principal_without_oid_is_401():
    with pytest.raises(HTTPException) as exc:
        parse_principal(_principal_header({"name": "Nobody"}))
    assert exc.value.status_code == 401


def test_resolve_user_creates_on_first_login():
    session = FakeSession(existing=None)
    auth = AuthContext(kind="principal", entra_oid="oid-1",
                       display_name="Alex E", email="m@example.com")
    user = resolve_user(session, auth)
    assert isinstance(user, AppUser)
    assert user.entra_oid == "oid-1"
    assert user.display_name == "Alex E"
    assert user.databricks_user_id is None  # nullable-until-known
    assert user.last_seen_at is not None
    assert session.added == [user]


def test_resolve_user_refreshes_existing():
    existing = AppUser(id=3, entra_oid="oid-1", display_name="Old",
                       email=None, avatar_url=None)
    session = FakeSession(existing=existing)
    auth = AuthContext(kind="principal", entra_oid="oid-1",
                       display_name="Alex E", email="m@example.com",
                       avatar_url="https://example.com/a.png")
    user = resolve_user(session, auth)
    assert user is existing and session.added == []
    assert user.display_name == "Alex E"
    assert user.email == "m@example.com"
    assert user.avatar_url == "https://example.com/a.png"
    assert user.last_seen_at is not None


def test_api_key_acts_as_owner(monkeypatch):
    monkeypatch.setenv("ZUG_OWNER_ENTRA_OID", "owner-oid")
    session = FakeSession(existing=None)
    user = resolve_user(session, AuthContext(kind="api_key"))
    assert user.entra_oid == "owner-oid"
    assert user.display_name is None  # filled on first browser login


def test_api_key_without_owner_env_fails_503(monkeypatch):
    monkeypatch.delenv("ZUG_OWNER_ENTRA_OID", raising=False)
    with pytest.raises(HTTPException) as exc:
        resolve_user(FakeSession(), AuthContext(kind="api_key"))
    assert exc.value.status_code == 503
    assert "ZUG_OWNER_ENTRA_OID" in exc.value.detail


def test_metrics_query_filters_by_user(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    owner = AppUser(id=42, entra_oid="test-owner-oid")
    session = FakeSession(existing=owner)
    app.dependency_overrides[get_session] = lambda: session
    try:
        r = client.get("/api/wealth/metrics", headers=KEY)
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200
    # definitions query + event + reading + exemption queries;
    # raw-layer queries must carry the user_id filter.
    raw = [str(s) for s in session.scalars_calls[1:]]
    assert len(raw) == 3
    assert all("user_id" in s for s in raw)


def test_event_upsert_carries_user_id(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    owner = AppUser(id=42, entra_oid="test-owner-oid")
    session = FakeSession(existing=owner)
    # _require_known also uses scalar; owner row is truthy, fine.
    app.dependency_overrides[get_session] = lambda: session
    try:
        r = client.post("/api/wealth/events", headers=KEY, json={
            "metric_key": "dentist_cleaning",
            "occurred_at": "2026-07-08T09:00:00Z", "source": "manual"})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 202
    stmt = session.execute_calls[0]
    assert stmt.compile().params["user_id"] == 42
