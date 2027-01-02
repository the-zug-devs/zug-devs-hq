"""Zug Devs HQ — one FastAPI app holding many personal tools.

Each tool is a module under app/modules/<name>/ with its own router mounted
at /api/<name>. The built TypeScript front end (web/dist) is served as
static files when present, so the whole platform is one process and one
container (Azure Container Apps in production).
"""

import logging
import os
import time
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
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


def register_spa(target: FastAPI, dist: Path, production: bool = False) -> None:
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
        if production and full_path in ("docs", "redoc", "openapi.json"):
            # Docs disabled in production; don't let the SPA fallback
            # mask that with a 200 index.html.
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (dist / full_path).resolve()
        if (
            full_path
            and candidate.is_file()
            and candidate.is_relative_to(dist.resolve())
        ):
            return FileResponse(candidate)
        return FileResponse(dist / "index.html")


def create_app() -> FastAPI:
    """Build the app. Interactive docs (/docs, /redoc, /openapi.json)
    are disabled when ZUG_ENV=production (set by Terraform in ACA):
    the schema is a map of the API and has no business on the public
    endpoint. Local dev keeps them."""
    production = os.environ.get("ZUG_ENV") == "production"
    app = FastAPI(
        title="Zug Devs HQ",
        version=VERSION,
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
    )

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
    # Agent surface: same routes under /api/agent/wealth, the only
    # Easy-Auth-exempt path (infra auth.tf). API-key only there --
    # exempt paths get no principal header injected, and an external
    # caller could spoof one, so app/auth.py ignores it on this path.
    app.include_router(wealth_router, prefix="/api/agent/wealth",
                       tags=["wealth-agent"])

    @app.get("/api/me")
    def me(x_ms_client_principal: str | None = Header(default=None)):
        """Signed-in identity for the header menu, from the Easy Auth
        principal header (/.auth/me returns SPA HTML here -- token
        store is off). Behind Easy Auth only; no header -> 401 and
        the frontend keeps its sample fallback."""
        from app.auth import _principal_trusted, parse_principal

        if not _principal_trusted(x_ms_client_principal):
            raise HTTPException(status_code=401,
                                detail="Authentication required.")
        auth = parse_principal(x_ms_client_principal)
        return {"name": auth.display_name, "email": auth.email,
                "avatar_url": auth.avatar_url}

    @app.get("/api/health")
    def health() -> dict:
        """Liveness probe used by CI, tests, and deploy health checks.
        Exempted from Easy Auth in Terraform; returns no personal data."""
        return {
            "status": "ok",
            "app": "zug-devs-hq",
            "version": VERSION,
            # prd/dev set by Terraform (ZUG_DEVS_ENVIRONMENT); the
            # UI badges dev so private staging is never
            # mistaken for prod. No personal data.
            "environment": os.environ.get("ZUG_DEVS_ENVIRONMENT", "local"),
            "modules": ["gym", "food", "wealth"],
        }

    # Serve the built front end if it exists (production / ACA).
    # In local dev, Vite serves the front end and proxies /api here.
    dist = Path(__file__).resolve().parent.parent / "web" / "dist"
    if dist.is_dir():
        register_spa(app, dist, production=production)

    return app


app = create_app()
