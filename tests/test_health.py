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
    assert body["modules"] == ["gym", "food", "wealth"]
    assert body["environment"] in {"prod", "dev", "local"}


def test_health_environment_from_env(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_ENVIRONMENT", "dev")
    assert client.get("/api/health").json()["environment"] == "dev"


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
    monkeypatch.delenv("ZUG_DEVS_AGENT_API_KEY", raising=False)
    assert client.post("/api/gym/sessions", json=SESSION).status_code == 503
    assert client.post("/api/food/counts", json=COUNT).status_code == 503


def test_writes_require_correct_key(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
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
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    bad = client.post(
        "/api/gym/sessions",
        json={"workout": "arms"},
        headers={"X-API-Key": "test-key"},
    )
    assert bad.status_code == 422


# SPA fallback behavior is covered exactly in tests/test_spa.py against
# a fixture dist, so it runs identically in CI (no web/dist) and locally.


def test_unknown_api_path_is_404():
    assert client.get("/api/nope").status_code == 404


def test_food_count_accepted_with_key(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    ok = client.post(
        "/api/food/counts", json=COUNT, headers={"X-API-Key": "test-key"}
    )
    assert ok.status_code == 202
    assert ok.json()["accepted"] is True
    assert ok.json()["name"] == "eggs"


@pytest.mark.parametrize(
    "path,payload",
    [
        # Missing required fields.
        ("/api/gym/sessions", {"workout": "leg"}),
        ("/api/food/counts", {"name": "eggs", "quantity": 12}),
        # Empty idempotency keys are rejected on both writes.
        ("/api/gym/sessions", {"workout": "leg", "idempotency_key": ""}),
        (
            "/api/food/counts",
            {**COUNT, "idempotency_key": ""},
        ),
        # Negative quantity / empty name are nonsense counts.
        ("/api/food/counts", {**COUNT, "quantity": -1}),
        ("/api/food/counts", {**COUNT, "name": ""}),
    ],
)
def test_write_validation_parity(monkeypatch, path, payload):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    response = client.post(
        path, json=payload, headers={"X-API-Key": "test-key"}
    )
    assert response.status_code == 422
