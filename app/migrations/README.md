# Migrations

Plain SQL files, applied in filename order, for now. Alembic is a
deferred decision — revisit when the first real schema (gym) lands and
migration count makes hand-applying painful.

Convention: `NNNN_short_description.sql`, forward-only, idempotent
where practical (`CREATE SCHEMA IF NOT EXISTS`, etc.). Record applied
files in a `public.schema_migrations` table once a runner exists;
until then, apply manually against Lakebase and note it in the PR.
