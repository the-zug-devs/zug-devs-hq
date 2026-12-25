"""Zug Devs HQ — one FastAPI app holding many personal tools.

Each tool is a module under app/modules/<name>/ with its own router mounted
at /api/<name>. The built TypeScript front end (web/dist) is served as
static files when present, so the whole platform is one process and one
Databricks App.
"""

import logging
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.modules.food.routes import router as food_router
from app.modules.gym.routes import router as gym_router
from app.modules.wealth.routes import router as wealth_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("zug-devs-hq")

VERSION = "0.1.0"

app = FastAPI(title="Zug Devs HQ", version=VERSION)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    logger.info(
        "%s %s -> %s (%.1f ms)",
        request.method,
        request.url.path,
        response.status_code,
        (time.perf_counter() - start) * 1000,
    )
    return response


app.include_router(gym_router, prefix="/api/gym", tags=["gym"])
app.include_router(food_router, prefix="/api/food", tags=["food"])
app.include_router(wealth_router, prefix="/api/wealth", tags=["wealth"])


@app.get("/api/health")
def health() -> dict:
    """Liveness probe used by CI, tests, and deploy health checks."""
    return {
        "status": "ok",
        "app": "zug-devs-hq",
        "version": VERSION,
        "modules": ["gym", "food", "wealth"],
    }


def register_spa(target: FastAPI, dist: Path) -> None:
    """Serve the built front end from ``dist`` on ``target``.

    SPA fallback: non-API paths return index.html so client-side routes
    like /gym survive a refresh; unknown /api paths stay honest 404s;
    real files in dist (favicon, etc.) are served as-is, but path
    traversal outside dist never is. Extracted as a function so tests
    can register it against a fixture dist — CI has no web/dist when
    the Python job runs.
    """
    assets = dist / "assets"
    if assets.is_dir():
        target.mount("/assets", StaticFiles(directory=assets), name="assets")

    @target.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (dist / full_path).resolve()
        if (
            full_path
            and candidate.is_file()
            and candidate.is_relative_to(dist.resolve())
        ):
            return FileResponse(candidate)
        return FileResponse(dist / "index.html")


# Serve the built front end if it exists (production / Databricks Apps).
# In local dev, Vite serves the front end and proxies /api here instead.
_dist = Path(__file__).resolve().parent.parent / "web" / "dist"
if _dist.is_dir():
    register_spa(app, _dist)
