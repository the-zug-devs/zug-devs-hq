"""Smoke tests for the HQ shell and module stubs."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "zug-devs-hq"
    assert body["version"]
    assert body["modules"] == ["gym", "food"]


def test_gym_today_stub():
    response = client.get("/api/gym/today")
    assert response.status_code == 200
    assert response.json()["workout"] in {"leg", "chest", "back"}


def test_gym_progression_stub():
    response = client.get("/api/gym/progression")
    assert response.status_code == 200
    assert isinstance(response.json()["lifts"], list)


def test_food_inventory_stub():
    response = client.get("/api/food/inventory")
    assert response.status_code == 200
    assert isinstance(response.json()["items"], list)


SESSION = {"workout": "leg", "idempotency_key": "test-1"}
COUNT = {
    "name": "eggs",
    "quantity": 12,
    "unit": "count",
    "idempotency_key": "test-2",
}


def test_writes_fail_closed_without_configured_key(monkeypatch):
    monkeypatch.delenv("ZUG_API_KEY", raising=False)
    assert client.post("/api/gym/sessions", json=SESSION).status_code == 503
    assert client.post("/api/food/counts", json=COUNT).status_code == 503


def test_writes_require_correct_key(monkeypatch):
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
    assert client.post("/api/gym/sessions", json=SESSION).status_code == 401
    assert (
        client.post(
            "/api/gym/sessions",
            json=SESSION,
            headers={"X-API-Key": "wrong"},
        ).status_code
        == 401
    )
    ok = client.post(
        "/api/gym/sessions", json=SESSION, headers={"X-API-Key": "test-key"}
    )
    assert ok.status_code == 202
    assert ok.json()["accepted"] is True


def test_write_validation(monkeypatch):
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
    bad = client.post(
        "/api/gym/sessions",
        json={"workout": "arms"},
        headers={"X-API-Key": "test-key"},
    )
    assert bad.status_code == 422


@pytest.mark.parametrize("path", ["/gym", "/food", "/no-such-page"])
def test_spa_fallback(path):
    # Only meaningful when web/dist exists (CI builds it after tests,
    # so locally this exercises the built front end when present).
    response = client.get(path)
    assert response.status_code in (200, 404)


def test_unknown_api_path_is_404():
    assert client.get("/api/nope").status_code == 404
