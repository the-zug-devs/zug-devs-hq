"""Lakebase/Postgres connection helper (SQLAlchemy).

Deployed environments (prd/dev Container Apps) authenticate to
Lakebase as a Databricks service principal via OAuth: Terraform
sets DATABRICKS_HOST, DATABRICKS_CLIENT_ID,
DATABRICKS_CLIENT_SECRET (Key Vault reference),
LAKEBASE_ENDPOINT_RESOURCE_NAME (the endpoint's resource path,
projects/.../branches/.../endpoints/...), PGHOST, PGUSER (the
service principal's client ID) and PGDATABASE. Database
credentials minted from the service principal expire after 60
minutes, so the engine injects a fresh credential as the Postgres
password on every new physical connection (SQLAlchemy do_connect
event) and recycles pooled connections after 45 minutes, before
any credential can expire in the pool.

A static LAKEBASE_DATABASE_URL (or libpq PG* names with
PGPASSWORD) is still accepted for local development and CI, where
tests run against an ephemeral Postgres and must not need
Databricks. Terraform no longer sets it in deployed environments,
so there is exactly one deployed auth path. Service-principal
env, when present, takes precedence and must be complete —
partial configuration fails closed rather than falling back.

TLS is always required (sslmode=require unless PGSSLMODE /
LAKEBASE_DATABASE_URL says otherwise). Schema is managed by
Alembic migrations in alembic/ (same engine factory, so
migrations mint credentials too); the wealth module reads/writes
through SQLAlchemy sessions from get_session().
"""

import os

# Migrations run as a deploy step (`alembic upgrade head`), never at app
# startup. Engine/session are lazy so imports never need a database.

_engine = None
_Session = None
_workspace_client = None

# Recycle pooled connections at 45 minutes: Lakebase database
# credentials expire after 60, so no pooled connection ever tries
# to re-authenticate with a dead credential.
POOL_RECYCLE_SECONDS = 2700

_SERVICE_PRINCIPAL_ENV = (
    "DATABRICKS_HOST",
    "DATABRICKS_CLIENT_ID",
    "DATABRICKS_CLIENT_SECRET",
    "LAKEBASE_ENDPOINT_RESOURCE_NAME",
    "PGHOST",
    "PGUSER",
)


def _service_principal_configured() -> bool:
    """True when any service-principal env is set (then all must be)."""
    return bool(
        os.environ.get("LAKEBASE_ENDPOINT_RESOURCE_NAME")
        or os.environ.get("DATABRICKS_CLIENT_ID")
    )


def _require_service_principal_env() -> None:
    missing = [name for name in _SERVICE_PRINCIPAL_ENV
               if not os.environ.get(name)]
    if missing:
        raise RuntimeError(
            "Database not configured: service-principal Lakebase auth "
            "is partially set; missing " + ", ".join(missing) + "."
        )


def sqlalchemy_url() -> str:
    """SQLAlchemy URL from env; RuntimeError if unconfigured.

    In service-principal mode the URL carries no password: the
    do_connect hook in create_database_engine() injects a freshly
    minted 60-minute credential on each new connection.
    """
    if _service_principal_configured():
        _require_service_principal_env()
        from sqlalchemy import URL

        return URL.create(
            "postgresql+psycopg",
            username=os.environ["PGUSER"],
            host=os.environ["PGHOST"],
            port=int(os.environ.get("PGPORT", "5432")),
            database=os.environ.get("PGDATABASE", "databricks_postgres"),
            query={"sslmode": os.environ.get("PGSSLMODE", "require")},
        ).render_as_string(hide_password=False)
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
        "Database not configured: set the service-principal Lakebase "
        "env (DATABRICKS_HOST, DATABRICKS_CLIENT_ID, "
        "DATABRICKS_CLIENT_SECRET, LAKEBASE_ENDPOINT_RESOURCE_NAME, "
        "PGHOST, PGUSER) or, for local/CI only, LAKEBASE_DATABASE_URL."
    )


def _get_workspace_client():
    """Lazily build (and cache) the Databricks SDK client.

    Credentials come from DATABRICKS_HOST / DATABRICKS_CLIENT_ID /
    DATABRICKS_CLIENT_SECRET in the environment; the SDK exchanges
    the service-principal secret for workspace OAuth tokens itself.
    Imported lazily so local/test runs without Databricks env never
    need the SDK configured.
    """
    global _workspace_client
    if _workspace_client is None:
        from databricks.sdk import WorkspaceClient

        _workspace_client = WorkspaceClient()
    return _workspace_client


def _mint_lakebase_credential() -> str:
    """Mint a fresh 60-minute Lakebase database credential."""
    credential = _get_workspace_client().postgres.generate_database_credential(
        endpoint=os.environ["LAKEBASE_ENDPOINT_RESOURCE_NAME"]
    )
    return credential.token


def _inject_lakebase_credential(dialect, conn_rec, cargs, cparams):
    """do_connect hook: fresh credential as password, per connection."""
    cparams["password"] = _mint_lakebase_credential()


def create_database_engine(**engine_kwargs):
    """Engine for the configured auth path (app + Alembic share this).

    Service-principal mode: pool_pre_ping, pool_recycle=2700, and a
    do_connect hook injecting a freshly minted credential as the
    password on every new physical connection. Static local/CI
    mode: plain engine over LAKEBASE_DATABASE_URL / PG* env.
    Extra kwargs (e.g. poolclass=NullPool for Alembic) pass through.
    """
    from sqlalchemy import create_engine, event

    if not _service_principal_configured():
        return create_engine(sqlalchemy_url(), pool_pre_ping=True,
                             **engine_kwargs)

    _require_service_principal_env()
    engine_kwargs.setdefault("pool_recycle", POOL_RECYCLE_SECONDS)
    engine = create_engine(sqlalchemy_url(), pool_pre_ping=True,
                           **engine_kwargs)

    event.listen(engine, "do_connect", _inject_lakebase_credential)
    return engine


def get_session():
    """FastAPI dependency: one SQLAlchemy session per request."""
    global _engine, _Session
    if _Session is None:
        from sqlalchemy.orm import sessionmaker

        _engine = create_database_engine()
        _Session = sessionmaker(bind=_engine, expire_on_commit=False)
    session = _Session()
    try:
        yield session
    finally:
        session.close()
