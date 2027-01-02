# Wealth metrics schema (EAV + SCD2, raw events/readings)

Design decisions (2026-12-26):

- **Auto-increment bigint PKs on every table** — industry standard, his
  explicit call. Natural identity lives in unique constraints.
- **Raw occurrences stored, judgments derived.** No weekly rollup
  table: things that happen go in `metric_event`, measurements in
  `metric_reading`. Change a target/window and history re-judges
  correctly, because nothing was pre-aggregated.
- **Nothing personal in source** (standing rule, 2026-12-26): this
  repo is public. Real metric definitions, targets, and names live
  **only in the database**, seeded privately at deploy time via
  `POST /api/wealth/definitions` from outside the repo. Migrations
  are schema-only (zero seed rows); sample data is a generic
  invented persona; tests/docs use made-up values only.
- **Exemptions, not vacations** (2027-01-01): `metric_exemption`
  records periods where the opportunity to do a metric did not
  exist. An office closure or a week with no scheduled event is
  not a vacation, so the table is named for the absence, with a
  `type` column (`vacation`, `office_closure`, `holiday`,
  `no_scheduled_event`, `other`). `metric_key` NULL covers every
  metric; set it to scope the exemption to one metric. Derivation
  computes an *expected target* per window: exempt days shrink a
  `gte` target in proportion to the window they cover, and a fully
  exempt window has expected target 0 and status NULL — unscored,
  never behind. The raw value is never rewritten, so "zero
  happened, zero was expected" stays distinct from "no record".
  Aggregations (year reviews, on-track rates) count only judged
  windows. `lte`/`eq` targets never scale.
- **No cadence kind.** "Dentist once every 6 months" is an ordinary
  metric: target 1, `comparison=gte`, `window_days=182`,
  `aggregation=count`.
- **`in_paper` boolean** on the definition (default true, SCD2
  versioned). Visibility is data: paper-facing queries filter
  `in_paper=true` — it excludes from the printed paper only. The web
  UI is the complete view: `in_paper=false` rows count in the app's
  KPI tiles, pillar counts, and achievement like any metric
  (no-record rows stay unscored). Long-window cadence rows (e.g. a
  twice-yearly appointment) are typically `in_paper=false`,
  rendered in their pillar as due-date rows.

- **`app_user` identity** (2026-12-26): `public.app_user` serves all
  modules — platform-level identity sits above the per-module
  schemas. Columns: bigint `id` PK, `entra_oid` unique,
  `display_name`/`email` (nullable until first browser login fills
  them from Entra claims), `avatar_url` NULL, `databricks_user_id`
  NULL unique (nullable-until-known for eventual Lakebase/Databricks
  identity mapping; Postgres unique allows multiple NULLs; no fake
  seed value), `created_at`/`last_seen_at`. No seed row: the owner's row
  is created on first authenticated request. `metric_event` and
  `metric_reading` carry `user_id` FKs; reads/writes filter to the
  current user, and idempotent uniques are
  `(user_id, metric_key, timestamp, source)`. Definitions stay
  **global** for now (per-user definitions are a future decision).
  Authenticated Entra requests upsert by oid (refreshing
  name/email/avatar/last_seen); API-key (machine) requests act as
  the owner named by `ZUG_OWNER_ENTRA_OID` — unset, they fail 503
  rather than silently misattribute data. Folded into the single
  `0001` initial migration under the pre-first-deploy squash rule.

> Sensitivity note: nothing financial/medical belongs on Databricks
> Free Edition (training-on-data clause). Schema-as-code is fine;
> real values go to paid Lakebase only.

## Tooling

SQLAlchemy models (`app/modules/wealth/models.py`) are the source of
truth. Alembic migrations (`alembic/versions/`) are hand-written where
autogenerate is weak (views, partial unique index). Migrations are
**schema-only — zero seed rows**. Definitions are data, seeded
privately at deploy time through the API from outside this repo;
an empty database returns an empty metrics list and the UI shows
its empty state.
Migrations run as a **deploy step** (`alembic upgrade head` in
deploy.yml, guard-skipped until the service-principal migration
secrets are set), never at app startup. Alembic uses the app.db
engine factory, so migrations authenticate as the environment's
Databricks service principal and mint a 60-minute Lakebase
credential at connect time (see architecture.md).

Migrations were **squashed pre-first-deploy (2026-12-26)**: no
database had ever been created anywhere, so the original
0001+0002+0003 chain was replaced by a single initial migration
(`0001`) creating the final schema directly. From first deploy
onward, migrations are append-only.

The ERD in [erd.md](erd.md) is generated from the models by
`scripts/gen_erd.py` (`make erd`, pre-commit hook); CI regenerates it
and fails if it differs.

## Layout

```mermaid
erDiagram
  metric_definition ||--o{ metric_event : "metric_key"
  metric_definition ||--o{ metric_reading : "metric_key"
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
    text aggregation "count|sum|avg|latest|diff|ratio"
    text formula_text "definition of record"
    boolean in_paper "false = app-only"
    date valid_from
    date valid_to "NULL = current"
    boolean is_current
  }
  metric_event {
    bigint id PK
    text metric_key
    timestamptz occurred_at
    numeric magnitude "optional"
    text source
    timestamptz recorded_at
  }
  metric_reading {
    bigint id PK
    text metric_key
    timestamptz measured_at
    numeric value
    text source
    timestamptz recorded_at
  }
  metric_exemption {
    bigint id PK
    text metric_key "NULL = every metric"
    date start_date
    date end_date
    text type "vacation|office_closure|holiday|no_scheduled_event|other"
    text reason
    text source
  }
```

Uniqueness: definition `(metric_key, version)` + one current per key
(partial unique index); event `(metric_key, occurred_at, source)`;
reading `(metric_key, measured_at, source)` — the latter two make
ingestion an idempotent upsert. Events/readings carry **no definition
version**: the judging version derives by temporal join on
`valid_from`/`valid_to`. View: `current_definition` only; derivation
lives in code (`app/modules/wealth/derive.py`), not SQL views.

## Aggregation semantics

Judged figure as of a moment, trailing window `(as_of - window_days,
as_of]`:

| aggregation | reads | figure |
|---|---|---|
| `count` | events | events in window; no events ever → NULL (no record, not behind); events exist, none in window → 0 |
| `sum` | readings | sum in window; no readings ever → NULL; none in window → 0 |
| `avg` | readings | mean in window; empty → NULL |
| `latest` | readings | most recent reading ≤ as_of (window ignored) |
| `diff` | readings | mean in window − mean in preceding window of same length; either side empty → NULL |
| `ratio` | readings | latest reading, stored precomputed by its source |

Goals use `avg`/`latest` and never get a status; `count` on a goal
and `count`/`diff` without `window_days` are rejected 422 at
definition POST. Due date for count metrics = last event +
`window_days`.

## SCD2 flow — changing a target

Workouts 3×/week → 4×/week: POST /api/wealth/definitions closes v1
(`valid_to`, `is_current=false`) and inserts v2. History derives each
week under the version valid that week (temporal join); nothing is
overwritten. Flipping `in_paper` is likewise a new version.

## Adding a metric

Insert one definition row (POST /definitions), then post raw data:
POST /events for occurrences, POST /readings for measurements —
idempotent upserts, unknown `metric_key` rejected 422. No migration,
no new column. GET /metrics derives status for all rows
(`?in_paper=true` for the paper); GET /metrics/{key}/history derives
the weekly judged series (trailing 104 weeks).

## Deriving judgment

Status = judged figure vs the expected target (nominal
`target_value` shrunk by exempt days in the window; see
Exemptions above) via `comparison` → `on_track`/`behind` (binary,
no Close tier); goals, unset targets, no-record rows, and fully
exempt windows (expected target 0) get NULL. GET /metrics and
GET /metrics/{key}/history both return `expected_target` and the
judged `status`, so no reader re-derives the adjustment.
