"""Unit tests for app/db.py — pool is mocked, no Postgres needed."""

from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest

from app import db

DB_ENV = ["DATABASE_URL", "PGHOST", "PGPORT", "PGDATABASE", "PGUSER",
          "PGPASSWORD", "PGSSLMODE"]


@pytest.fixture(autouse=True)
def clean_db_env(monkeypatch):
    for var in DB_ENV:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(db, "_pool", None)


# --- _conninfo -----------------------------------------------------------

def test_conninfo_unconfigured_is_none():
    assert db._conninfo() is None


def test_conninfo_database_url_gets_sslmode_appended(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@host:5432/db")
    assert db._conninfo() == (
        "postgresql://u:p@host:5432/db?sslmode=require"
    )


def test_conninfo_database_url_with_query_uses_ampersand(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://u:p@host/db?application_name=hq"
    )
    assert db._conninfo().endswith("&sslmode=require")


def test_conninfo_database_url_keeps_explicit_sslmode(monkeypatch):
    url = "postgresql://u:p@host/db?sslmode=verify-full"
    monkeypatch.setenv("DATABASE_URL", url)
    assert db._conninfo() == url


def test_conninfo_pghost_requires_tls_by_default(monkeypatch):
    monkeypatch.setenv("PGHOST", "lakebase.example")
    monkeypatch.setenv("PGUSER", "appuser")
    # Only sslmode is baked in; PGHOST/PGUSER/etc. are read by libpq
    # from the environment at connect time.
    assert db._conninfo() == "sslmode=require"


def test_conninfo_pghost_honours_pgsslmode(monkeypatch):
    monkeypatch.setenv("PGHOST", "localhost")
    monkeypatch.setenv("PGSSLMODE", "disable")
    assert "sslmode=disable" in db._conninfo()


# --- _get_pool -----------------------------------------------------------

def test_get_pool_unconfigured_raises():
    with pytest.raises(RuntimeError, match="Database not configured"):
        db._get_pool()


def test_get_pool_creates_once_and_caches(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@host/db")
    pool_cls = MagicMock(name="ConnectionPool")
    monkeypatch.setattr(db, "ConnectionPool", pool_cls)

    first = db._get_pool()
    second = db._get_pool()

    assert first is second
    pool_cls.assert_called_once_with(
        "postgresql://u:p@host/db?sslmode=require",
        min_size=1,
        max_size=5,
        open=True,
    )


# --- connection ----------------------------------------------------------

def _fake_pool(conn):
    pool = MagicMock(name="pool")

    @contextmanager
    def fake_connection():
        yield conn

    pool.connection = fake_connection
    return pool


def test_connection_rejects_unknown_schema(monkeypatch):
    # Allowlist check must fire before any pool/DB access.
    monkeypatch.setattr(
        db, "_get_pool", MagicMock(side_effect=AssertionError("no pool"))
    )
    with pytest.raises(ValueError, match="Unknown schema"):
        with db.connection("gym; DROP TABLE users"):
            pass


@pytest.mark.parametrize("schema", ["gym", "food", "public"])
def test_connection_sets_search_path(monkeypatch, schema):
    conn = MagicMock(name="conn")
    monkeypatch.setattr(db, "_get_pool", lambda: _fake_pool(conn))

    with db.connection(schema) as yielded:
        assert yielded is conn

    conn.execute.assert_called_once_with(
        f'SET search_path TO "{schema}", public'
    )


def test_connection_without_schema_skips_search_path(monkeypatch):
    conn = MagicMock(name="conn")
    monkeypatch.setattr(db, "_get_pool", lambda: _fake_pool(conn))

    with db.connection() as yielded:
        assert yielded is conn

    conn.execute.assert_not_called()
