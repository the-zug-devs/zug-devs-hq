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
- **Push-in data design.** The app does not pull from external services
  at request time. Data is pushed in through authenticated API
  endpoints (by the owner, an assistant, or a scheduled GitHub Actions
  job), and the app serves what it holds. (Born of Free Edition's
  restricted egress; kept because it is simpler and safer.)

## Hosting: Azure Container Apps + paid Lakebase

Target architecture, decided 2026-12-25 — full reasoning, diagram,
and costs in [docs/architecture.md](docs/architecture.md):

- **App tier: Azure Container Apps** (Consumption, scale-to-zero,
  ~$0 inside the free grant). One container: FastAPI serving the API
  and the built front end (`Dockerfile`).
- **Data tier: paid Lakebase** in an Azure Databricks workspace
  (Premium). Paid tiers exclude training on customer data, so real
  wealth/health values may live there. Databricks Free Edition
  reserves training rights — it is a sandbox for experiments only,
  and the bundle files in this repo (`databricks.yml`, `app.yaml`)
  are that experiment, not the production deploy path.
- **Why not Databricks Apps:** no idle auto-stop for code-first apps;
  an idle Medium app bills ~$150/month. Scale-to-zero exists only in
  Beta for Genie App Builder micro-apps. If that runtime opens to
  code-first apps, migrating back is a redeploy — see the migration
  path in the architecture doc.
- **Infrastructure:** Terraform in
  [zug-devs-infra](https://github.com/the-zug-devs/zug-devs-infra),
  plan → show → approve → apply.

## Deploy flow

Push to `main` → CI (backend tests + coverage gate, front-end tests,
typecheck, build; any failure fails CI) → deploy workflow builds the
Docker image, pushes it to GHCR, runs Alembic migrations against
Lakebase, and rolls a new Container Apps revision
(`az containerapp update`). Terraform owns the app's shape and ignores
the live image tag. Until the Azure OIDC variables are configured,
the deploy workflow skips with a notice so CI stays green.

## Write authentication

All `POST` endpoints require an `X-API-Key` header matching the
`ZUG_API_KEY` environment variable, compared in constant time. Writes
**fail closed**: if `ZUG_API_KEY` is unset, every write is refused with
503. Set the key as a Container Apps secret via Terraform's sensitive
`zug_api_key` variable (and in the caller's secret store) — never
commit it.
Generate one with e.g. `openssl rand -hex 32`. Reads (`GET`) are currently unauthenticated on the public Container
Apps endpoint; whether they need Entra ID in front of ACA is an open
decision, noted here so it is made deliberately.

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
   decisions revisitable. Real values seed only into paid Lakebase,
   never Free Edition (training-on-data clause).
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
Dockerfile           one container: FastAPI + built front end (ACA)
docs/architecture.md target architecture + decision record
databricks.yml       Free Edition bundle (experimental, not prod)
app.yaml             Databricks Apps run command (experimental)
.github/workflows/   ci.yml, deploy.yml (ACA), wake.yml (Free Ed. only)
tests/               pytest
pyproject.toml       ruff + pytest config, pinned dependencies
openapi.json         exported API schema (source for TS types)
```
