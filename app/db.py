"""Lakebase/Postgres connection helper.

All configuration comes from environment variables — on Databricks Apps
these are injected from the app's Lakebase resource binding; locally, set
them in your shell or a .env file (never committed).

Expected variables (standard libpq names):
    PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD
or a single DATABASE_URL.
"""

import os
from contextlib import contextmanager
from typing import Iterator, Optional

import psycopg


def _conninfo() -> Optional[str]:
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    if os.environ.get("PGHOST"):
        # Let libpq read the PG* variables itself.
        return ""
    return None


def is_configured() -> bool:
    """True when database settings are present in the environment."""
    return _conninfo() is not None


@contextmanager
def connection(schema: Optional[str] = None) -> Iterator[psycopg.Connection]:
    """Yield a Postgres connection, optionally scoped to a module schema.

    Each module owns one schema (gym, food, ...) so modules stay isolated
    inside the single Lakebase project.
    """
    conninfo = _conninfo()
    if conninfo is None:
        raise RuntimeError(
            "Database not configured: set DATABASE_URL or PGHOST/PGUSER/"
            "PGPASSWORD/PGDATABASE environment variables."
        )
    with psycopg.connect(conninfo) as conn:
        if schema:
            # Schema names are internal constants, never user input.
            conn.execute(f'SET search_path TO "{schema}", public')
        yield conn
