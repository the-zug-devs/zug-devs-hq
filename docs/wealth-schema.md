# Wealth metrics schema (EAV + SCD2)

Decisions (revisitable): formula stored as descriptive text + structured
fields (`window_days`, `aggregation`), judgment derived in views/code —
not executable SQL. Values are weekly raw, `week_start` = Sunday of the
Sun–Sat week. Daily raw values can be added later as a second table
without breaking this one.

> Sensitivity note: the README says nothing financial/medical belongs on
> Databricks Free Edition (training-on-data clause). Net worth / weight /
> heart-rate values are exactly that. Schema-as-code is fine; decide
> before seeding real values into Lakebase.

## Tooling

SQLAlchemy models (`app/modules/wealth/models.py`) are the source of
truth. Alembic migrations (`alembic/versions/`) are hand-written where
autogenerate is weak (views, partial unique index). Seed definitions
are a **data migration** (0002), not a script, so the deploy migration
step guarantees definitions exist wherever the schema does. Migrations
run as a **deploy step** (`alembic upgrade head` in deploy.yml,
guard-skipped without the DATABASE_URL secret), never at app startup.

The ERD in [erd.md](erd.md) is generated from the models by
`scripts/gen_erd.py` (`make erd`, pre-commit hook); CI regenerates it
and fails if it differs, keeping it constantly up-to-date.

## Layout

```mermaid
erDiagram
  metric_definition ||--o{ metric_value : "metric_key"
  metric_definition {
    bigint id PK
    text metric_key "stable slug"
    int version
    text name
    text wealth "physical|mental|social|financial|time"
    text kind "goal|metric"
    text unit
    numeric target_value "NULL = unset"
    text comparison "gte|lte|eq"
    int window_days
    text aggregation "sum|avg|latest|diff|ratio"
    text formula_text "definition of record"
    date valid_from
    date valid_to "NULL = current"
    boolean is_current
  }
  metric_value {
    bigint id PK
    text metric_key
    date week_start "Sunday"
    numeric value "raw"
    text source
    timestamptz recorded_at
  }
```

Views: `current_definition` (is_current rows), `metric_status` (current
definition + latest value + derived binary status; goals/unset/missing
get NULL status), `weekly_history` (values joined to current names).
Uniqueness: `(metric_key, version)`, one current per key (partial
unique index), `(metric_key, week_start)` for values.

## SCD2 flow — changing a target

Sleep target 7h50m → 8h effective 2027-01-03: POST /api/wealth/definitions
closes v1 (`valid_to=2027-01-03, is_current=false`) and inserts v2 with
the new target. Old weeks can still be judged against v1 by joining on
`week_start >= valid_from AND (valid_to IS NULL OR week_start < valid_to)`.
Nothing is overwritten; the definition history is the audit trail.

## Adding a metric

Insert one definition row (POST /definitions) and start posting values
(POST /values, idempotent upsert per week). No migration, no new column.

## Deriving judgment

Raw values only are stored. Status = compare judged figure to
`target_value` via `comparison` → `on_track`/`behind` (binary, no Close
tier). Goals (body weight, resting heart rate, net worth) never get a
status. Windowed judging (trailing 4-week sums, vacation adjustment)
happens in the reader using `window_days`/`aggregation`/`formula_text`;
`metric_status` compares the latest weekly raw value as a first cut.
