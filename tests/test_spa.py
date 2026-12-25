"""SPA fallback tests against a fixture dist.

CI's Python job has no web/dist, so these register the fallback on a
throwaway FastAPI app with a minimal dist built in tmp_path. Unlike the
old smoke test, every assertion here is exact — no 200-or-404.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import register_spa

INDEX = "<!doctype html><title>Zug Devs HQ</title><div id=root></div>"


@pytest.fixture()
def spa_client(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX)
    (dist / "favicon.svg").write_text("<svg/>")
    (dist / "assets" / "app.js").write_text("console.log('hq')")
    # A secret outside dist that traversal must never reach.
    (tmp_path / "secret.txt").write_text("TOP-SECRET")

    fixture_app = FastAPI()
    register_spa(fixture_app, dist)
    return TestClient(fixture_app)


@pytest.mark.parametrize("path", ["/", "/gym", "/food", "/no-such-page"])
def test_spa_routes_serve_index(spa_client, path):
    response = spa_client.get(path)
    assert response.status_code == 200
    assert response.text == INDEX


def test_static_file_in_dist_is_served(spa_client):
    response = spa_client.get("/favicon.svg")
    assert response.status_code == 200
    assert response.text == "<svg/>"


def test_assets_mount_is_served(spa_client):
    response = spa_client.get("/assets/app.js")
    assert response.status_code == 200
    assert "console.log" in response.text


def test_unknown_api_path_stays_404(spa_client):
    response = spa_client.get("/api/nope")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not found"}


@pytest.mark.parametrize(
    "path",
    [
        "/../secret.txt",
        "/%2e%2e/secret.txt",
        "/assets/../../secret.txt",
        "/..%2fsecret.txt",
    ],
)
def test_path_traversal_never_escapes_dist(spa_client, path):
    response = spa_client.get(path)
    assert "TOP-SECRET" not in response.text
    # Falls back to the SPA shell (or 404s) — never the file itself.
    assert response.status_code in (200, 404)
    if response.status_code == 200:
        assert response.text == INDEX
