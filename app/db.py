"""Lakebase/Postgres connection helper (SQLAlchemy).

All configuration comes from environment variables — never committed:
a single LAKEBASE_DATABASE_URL, or standard libpq names PGHOST, PGPORT,
PGDATABASE, PGUSER, PGPASSWORD (PGSSLMODE optional).

TLS is always required (sslmode=require unless LAKEBASE_DATABASE_URL/PGSSLMODE
says otherwise). Schema is managed by Alembic migrations in alembic/;
the wealth module reads/writes through SQLAlchemy sessions from
get_session().
"""

import os

# Migrations run as a deploy step (`alembic upgrade head`), never at app
# startup. Engine/session are lazy so imports never need a database.

_engine = None
_Session = None


def sqlalchemy_url() -> str:
    """SQLAlchemy URL from LAKEBASE_DATABASE_URL or PG* env; RuntimeError if unset."""
    url = os.environ.get("LAKEBASE_DATABASE_URL")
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
        "Database not configured: set LAKEBASE_DATABASE_URL or "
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
