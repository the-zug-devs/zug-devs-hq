"""Unit tests for app/db.py — URL building only, no Postgres needed."""

import pytest

from app import db

DB_ENV = ["LAKEBASE_DATABASE_URL", "PGHOST", "PGPORT", "PGDATABASE", "PGUSER",
          "PGPASSWORD", "PGSSLMODE"]


@pytest.fixture(autouse=True)
def clean_db_env(monkeypatch):
    for var in DB_ENV:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(db, "_Session", None)
    monkeypatch.setattr(db, "_engine", None)


def test_sqlalchemy_url_unconfigured_raises():
    with pytest.raises(RuntimeError, match="Database not configured"):
        db.sqlalchemy_url()


def test_sqlalchemy_url_lakebase_database_url_gets_driver_and_sslmode(monkeypatch):
    monkeypatch.setenv("LAKEBASE_DATABASE_URL", "postgresql://u:p@host:5432/db")
    assert db.sqlalchemy_url() == (
        "postgresql+psycopg://u:p@host:5432/db?sslmode=require"
    )


def test_sqlalchemy_url_keeps_explicit_sslmode(monkeypatch):
    url = "postgresql://u:p@host/db?sslmode=verify-full"
    monkeypatch.setenv("LAKEBASE_DATABASE_URL", url)
    assert db.sqlalchemy_url() == (
        "postgresql+psycopg://u:p@host/db?sslmode=verify-full"
    )


def test_sqlalchemy_url_pghost_requires_tls_by_default(monkeypatch):
    monkeypatch.setenv("PGHOST", "lakebase.example")
    monkeypatch.setenv("PGUSER", "appuser")
    monkeypatch.setenv("PGDATABASE", "appdb")
    url = db.sqlalchemy_url()
    assert url.startswith("postgresql+psycopg://appuser@lakebase.example")
    assert "sslmode=require" in url
