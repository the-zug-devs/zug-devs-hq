"""Unit tests for app/db.py — URL/engine building, no Postgres needed.

Service-principal mode is tested with a fake WorkspaceClient
(monkeypatched in); no network, no Databricks.
"""

from types import SimpleNamespace

import pytest
from sqlalchemy import event

from app import db

DB_ENV = ["LAKEBASE_DATABASE_URL", "PGHOST", "PGPORT", "PGDATABASE", "PGUSER",
          "PGPASSWORD", "PGSSLMODE", "DATABRICKS_HOST", "DATABRICKS_CLIENT_ID",
          "DATABRICKS_CLIENT_SECRET", "LAKEBASE_ENDPOINT_RESOURCE_NAME"]

SERVICE_PRINCIPAL_ENV = {
    "DATABRICKS_HOST": "https://workspace.example",
    "DATABRICKS_CLIENT_ID": "00000000-0000-0000-0000-000000000001",
    "DATABRICKS_CLIENT_SECRET": "test-secret-not-real",
    "LAKEBASE_ENDPOINT_RESOURCE_NAME":
        "projects/example/branches/production/endpoints/primary",
    "PGHOST": "lakebase.example",
    "PGUSER": "00000000-0000-0000-0000-000000000001",
    "PGDATABASE": "databricks_postgres",
}


@pytest.fixture(autouse=True)
def clean_db_env(monkeypatch):
    for var in DB_ENV:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(db, "_Session", None)
    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(db, "_workspace_client", None)


@pytest.fixture
def service_principal_env(monkeypatch):
    for name, value in SERVICE_PRINCIPAL_ENV.items():
        monkeypatch.setenv(name, value)


def test_sqlalchemy_url_unconfigured_raises():
    with pytest.raises(RuntimeError, match="Database not configured"):
        db.sqlalchemy_url()


def test_create_database_engine_unconfigured_raises():
    with pytest.raises(RuntimeError, match="Database not configured"):
        db.create_database_engine()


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


def test_service_principal_url_has_no_password(service_principal_env):
    url = db.sqlalchemy_url()
    assert url.startswith(
        "postgresql+psycopg://00000000-0000-0000-0000-000000000001"
        "@lakebase.example:5432/databricks_postgres"
    )
    assert "test-secret-not-real" not in url
    assert "sslmode=require" in url


def test_service_principal_partial_env_fails_closed(monkeypatch):
    # Endpoint set but the rest missing: must raise, never fall
    # back to a static URL that happens to also be present.
    monkeypatch.setenv("LAKEBASE_ENDPOINT_RESOURCE_NAME",
                       "projects/example/branches/production/endpoints/primary")
    monkeypatch.setenv("LAKEBASE_DATABASE_URL", "postgresql://u:p@host/db")
    with pytest.raises(RuntimeError, match="partially set"):
        db.sqlalchemy_url()
    with pytest.raises(RuntimeError, match="partially set"):
        db.create_database_engine()


def test_service_principal_engine_recycles_and_injects_credential(
        service_principal_env, monkeypatch):
    minted_for = []

    def fake_generate_database_credential(endpoint):
        minted_for.append(endpoint)
        return SimpleNamespace(token="minted-credential")

    fake_client = SimpleNamespace(
        postgres=SimpleNamespace(
            generate_database_credential=fake_generate_database_credential))
    monkeypatch.setattr(db, "_get_workspace_client", lambda: fake_client)

    engine = db.create_database_engine()
    try:
        assert engine.pool._recycle == db.POOL_RECYCLE_SECONDS == 2700
        assert event.contains(engine, "do_connect",
                              db._inject_lakebase_credential)
        # Fire the hook the way SQLAlchemy would on a new physical
        # connection, without opening one.
        cparams = {"host": "lakebase.example"}
        db._inject_lakebase_credential(None, None, (), cparams)
        assert cparams["password"] == "minted-credential"
        assert minted_for == [
            "projects/example/branches/production/endpoints/primary"]
    finally:
        engine.dispose()



def test_static_engine_has_no_credential_hook(monkeypatch):
    monkeypatch.setenv("LAKEBASE_DATABASE_URL", "postgresql://u:p@host/db")
    engine = db.create_database_engine()
    try:
        assert engine.pool._recycle == -1
    finally:
        engine.dispose()
