"""Smoke tests for the HQ shell and module stubs."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "zug-devs-hq"
    assert body["modules"] == ["gym", "food"]


def test_gym_today_stub():
    response = client.get("/api/gym/today")
    assert response.status_code == 200
    assert response.json()["workout"] in {"leg", "chest", "back"}


def test_food_inventory_stub():
    response = client.get("/api/food/inventory")
    assert response.status_code == 200
    assert isinstance(response.json()["items"], list)
