# Zug Devs HQ

One app holding many personal tools — a gym page, a food tracker, and whatever
comes next — instead of one app per tool. Built by The Zug Devs (a pun on a
married name, Zugschwert-Dev, and the day job).

This is a personal platform with three jobs: be genuinely useful day to day,
serve as practice for the Databricks + GitHub Actions patterns used at work,
and stand as a public portfolio piece.

## Architecture

- **One shell app, many modules.** Each tool is a module with its own API
  routes, models, and database schema, mounted inside a single application.
  Adding a tool means adding a folder, not provisioning a new app.
- **FastAPI backend** (`app/`) serving JSON APIs under `/api/<module>/...`
  and the built front end as static files. One process, one deploy, no CORS.
- **TypeScript + React front end** (`web/`), built with Vite. The shell
  provides navigation; each module gets a page. Component stack:
  **Tailwind CSS + shadcn/ui** (Radix primitives; components copied into
  `web/src/components/ui` and owned by this repo, not a black-box library),
  **lucide-react** icons, **TanStack Query** for API data fetching, and
  **react-router** for page routing, and **Recharts** (via the shadcn-style
  `ChartContainer`) for charts. New shadcn components are added one at
  a time as pages need them (`components.json` holds the conventions).
- **Lakebase Postgres** for data, one schema per module (`gym`, `food`,
  `wealth`, ...). SQLAlchemy models are the schema source of truth;
  Alembic migrations run as a deploy step, never at app startup.
  The ERD ([docs/erd.md](docs/erd.md)) is generated from the models;
  CI fails if it is stale. Connection settings come from environment
  variables; no secrets in code.
- **Push-in data design.** The app runs on Databricks Free Edition, where
  outbound internet is restricted to a limited set of trusted domains. So the
  app does not pull from external services at request time. Data is pushed in
  through authenticated API endpoints (by the owner, an assistant, or a
  scheduled GitHub Actions job), and the app serves what it holds.

## Hosting: Databricks Free Edition, honestly

Deployed as a Databricks App on Free Edition. The known prices of free,
accepted up front:

- Apps auto-stop 24 hours after being started, updated, or redeployed, and
  must be restarted. A scheduled GitHub Actions `bundle run` can wake the
  app each morning; that is a workaround, not a guarantee.
- Daily fair-use quota: exceed it and compute shuts down for the rest of the
  day. Data survives.
- Serverless only, restricted outbound internet (see push-in design above).
- No account console or account-level APIs, so the documented OIDC
  federation path for CI/CD is unavailable. GitHub Actions authenticates
  with a stored credential (service-principal OAuth secret or PAT) in
  GitHub secrets.
- Non-commercial use only, and Databricks reserves the right to train on
  Free Edition data — so nothing financial or medical lives here. Gym
  weights and food counts are the right sensitivity level.

The app is kept portable (standard FastAPI, standard Postgres) so moving to
another host later is a redeploy, not a rewrite.

## Deploy flow

Push to `main` → GitHub Actions runs CI (Python tests, web typecheck/build)
→ deploy workflow installs the Databricks CLI and runs:

```text
databricks bundle validate
databricks bundle deploy
databricks bundle run zug-devs-hq   # deploy alone does not restart the app
```

Required GitHub secrets: `DATABRICKS_HOST` (workspace URL) and
`DATABRICKS_TOKEN`. Until they are set, the deploy workflow skips with a
notice so CI stays green. Deploy runs only after CI passes on `main`
(`workflow_run`), and a scheduled wake-up workflow restarts the app each
morning against the 24-hour auto-stop.

## Write authentication

All `POST` endpoints require an `X-API-Key` header matching the
`ZUG_API_KEY` environment variable, compared in constant time. Writes
**fail closed**: if `ZUG_API_KEY` is unset, every write is refused with
503. Set the key as a Databricks app secret / environment variable in
the workspace (and in the caller's secret store) — never commit it.
Generate one with e.g. `openssl rand -hex 32`. Reads (`GET`) currently
rely on Databricks Apps workspace authentication; whether they need
more is an open decision, noted here so it is made deliberately.

## API types

Front-end types are generated from the FastAPI OpenAPI schema — do not
hand-copy models into TypeScript. After changing an API model:

```bash
python scripts/export_openapi.py   # writes openapi.json
cd web && npm run gen:types        # writes src/lib/api-types.ts
```

Commit `openapi.json` and `web/src/lib/api-types.ts` with the change.

Infrastructure (the app resource, Lakebase project, permissions) is managed
with Terraform in the companion repo,
[zug-devs-infra](https://github.com/the-zug-devs/zug-devs-infra).

## Local development

Backend (from repo root):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r app/requirements.txt
ZUG_API_KEY=dev-key uvicorn app.main:app --reload --port 8000
```

Front end (separate terminal; Vite proxies `/api` to port 8000):

```bash
cd web
npm ci
npm run dev
```

Tests:

```bash
pip install -r app/requirements.txt pytest httpx ruff
pytest
ruff check app tests scripts
```

## Roadmap

1. **Gym** (first): today's brief — next workout in the Leg → Chest → Back
   rotation, target weights from last session's "can do", rack heights,
   elliptical — plus a progression view over months. Logging stays
   voice/chat-first through the API; the page earns its place with what a
   notes app cannot show.
2. **Food** (second): inventory counts, running-short warnings, subscription
   cadence. The app shows counts; it never orders anything.
3. **Wealth metrics**: EAV + SCD2 schema in Lakebase — see
   [docs/wealth-schema.md](docs/wealth-schema.md). Formula stored as
   descriptive text + structured fields, weekly raw values; both
   decisions revisitable. Sensitivity: see the note in that doc before
   seeding real financial/health values on Free Edition.
4. Later modules as they earn their place: cards, poker.

## Layout

```text
app/
  main.py            FastAPI app: API routers + static front end
  db.py              Lakebase/Postgres connection helper (env-configured)
  modules/
    gym/routes.py    /api/gym/*
    food/routes.py   /api/food/*
    wealth/routes.py /api/wealth/*
web/
  src/
    App.tsx          shell + navigation
    pages/Gym.tsx
    pages/Food.tsx
databricks.yml       bundle declaring the one app resource
app.yaml             Databricks Apps run command
.github/workflows/   ci.yml, deploy.yml, wake.yml
tests/               pytest
pyproject.toml       ruff + pytest config, pinned dependencies
openapi.json         exported API schema (source for TS types)
```
