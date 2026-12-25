"""Lakebase/Postgres connection helper.

All configuration comes from environment variables — on Databricks Apps
these are injected from the app's Lakebase resource binding; locally, set
them in your shell or a .env file (never committed).

Expected variables (standard libpq names):
    PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD
or a single DATABASE_URL.

Connections come from a small pool and always require TLS
(sslmode=require unless PGSSLMODE/DATABASE_URL says otherwise).
Schema migrations are plain SQL files in app/migrations/ for now;
Alembic is a deferred decision (see app/migrations/README.md).
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool

# Module schemas are internal constants, never user input; the allowlist
# keeps it that way even if a future caller passes something dynamic.
ALLOWED_SCHEMAS = frozenset({"gym", "food", "wealth", "public"})

_pool: ConnectionPool | None = None


def _conninfo() -> str | None:
    url = os.environ.get("DATABASE_URL")
    if url:
        if "sslmode=" not in url:
            url += ("&" if "?" in url else "?") + "sslmode=require"
        return url
    if os.environ.get("PGHOST"):
        return make_conninfo(
            "",
            sslmode=os.environ.get("PGSSLMODE", "require"),
        )
    return None


def _get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        conninfo = _conninfo()
        if conninfo is None:
            raise RuntimeError(
                "Database not configured: set DATABASE_URL or "
                "PGHOST/PGUSER/PGPASSWORD/PGDATABASE environment variables."
            )
        _pool = ConnectionPool(conninfo, min_size=1, max_size=5, open=True)
    return _pool


@contextmanager
def connection(schema: str | None = None) -> Iterator[psycopg.Connection]:
    """Yield a pooled Postgres connection, optionally schema-scoped.

    Each module owns one schema (gym, food, ...) so modules stay isolated
    inside the single Lakebase project.
    """
    if schema is not None and schema not in ALLOWED_SCHEMAS:
        raise ValueError(f"Unknown schema: {schema!r}")
    with _get_pool().connection() as conn:
        if schema:
            conn.execute(f'SET search_path TO "{schema}", public')
        yield conn


# --- SQLAlchemy (Alembic migrations + wealth module) -------------------
# Migrations run as a deploy step (`alembic upgrade head`), never at app
# startup. Engine/session are lazy so imports never need a database.

_engine = None
_Session = None


def sqlalchemy_url() -> str:
    """SQLAlchemy URL from DATABASE_URL or PG* env; RuntimeError if unset."""
    url = os.environ.get("DATABASE_URL")
    if url:
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        if "sslmode=" not in url:
            url += ("&" if "?" in url else "?") + "sslmode=require"
        return url
    if os.environ.get("PGHOST"):
        from sqlalchemy import URL

        return URL.create(
            "postgresql+psycopg",
            username=os.environ.get("PGUSER"),
            password=os.environ.get("PGPASSWORD"),
            host=os.environ["PGHOST"],
            port=int(os.environ.get("PGPORT", "5432")),
            database=os.environ.get("PGDATABASE"),
            query={"sslmode": os.environ.get("PGSSLMODE", "require")},
        ).render_as_string(hide_password=False)
    raise RuntimeError(
        "Database not configured: set DATABASE_URL or "
        "PGHOST/PGUSER/PGPASSWORD/PGDATABASE environment variables."
    )


def get_session():
    """FastAPI dependency: one SQLAlchemy session per request."""
    global _engine, _Session
    if _Session is None:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        _engine = create_engine(sqlalchemy_url(), pool_pre_ping=True)
        _Session = sessionmaker(bind=_engine, expire_on_commit=False)
    session = _Session()
    try:
        yield session
    finally:
        session.close()
