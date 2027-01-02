"""Alembic environment.

Uses the app.db engine factory, so migrations authenticate the
same way the app does: service-principal OAuth with a freshly
minted Lakebase credential in deployed environments, static
LAKEBASE_DATABASE_URL / PG* env for local/CI ephemeral Postgres.
"""

from logging.config import fileConfig

from sqlalchemy import pool

import app.models  # noqa: F401  (app_user in metadata)
from alembic import context
from app.db import create_database_engine, sqlalchemy_url
from app.models import Base
from app.modules.wealth import models as _wealth_models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(url=sqlalchemy_url(), target_metadata=target_metadata,
                      literal_binds=True, include_schemas=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # NullPool: one connection for the migration run; in
    # service-principal mode the do_connect hook mints its
    # 60-minute credential at connect time.
    connectable = create_database_engine(poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection,
                          target_metadata=target_metadata,
                          include_schemas=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
