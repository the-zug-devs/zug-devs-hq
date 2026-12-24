"""Zug Devs HQ — one FastAPI app holding many personal tools.

Each tool is a module under app/modules/<name>/ with its own router mounted
at /api/<name>. The built TypeScript front end (web/dist) is served as
static files when present, so the whole platform is one process and one
Databricks App.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from modules.food.routes import router as food_router
from modules.gym.routes import router as gym_router

app = FastAPI(title="Zug Devs HQ", version="0.1.0")

app.include_router(gym_router, prefix="/api/gym", tags=["gym"])
app.include_router(food_router, prefix="/api/food", tags=["food"])


@app.get("/api/health")
def health() -> dict:
    """Liveness probe used by CI, tests, and deploy health checks."""
    return {"status": "ok", "app": "zug-devs-hq", "modules": ["gym", "food"]}


# Serve the built front end if it exists (production / Databricks Apps).
# In local dev, Vite serves the front end and proxies /api here instead.
_dist = Path(__file__).resolve().parent.parent / "web" / "dist"
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")
