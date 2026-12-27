<p align="center">
  <img src="web/public/crest.svg" alt="The Zug Devs crest" width="240" />
</p>

# Zug Devs HQ

One app holding many personal tools — a gym page, a food tracker, and whatever
comes next — instead of one app per tool. Built by The Zug Devs (a pun on a
married name, Zugschwert-Dev, and the day job).

This is a personal platform with three jobs: be genuinely useful day to day,
serve as practice for the Databricks + GitHub Actions patterns used at work,
and stand as a public portfolio piece.

> **Public repo:** sample data here is entirely invented — no real
> financial, health, or personal values are ever committed. See
> [AGENTS.md](AGENTS.md).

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

## Authentication (decided 2026-12-25)

**Entra Easy Auth for humans, API key for machines.**

- Azure Container Apps Easy Auth (Microsoft Entra ID) gates the
  browser surface: unauthenticated browser requests redirect to
  Entra login, and only the owner's account is assigned to the app
  registration. Setup steps live in zug-devs-infra
  `docs/entra-easy-auth.md`.
- `/api/wealth/*` and `/api/health` are exempted from Easy Auth at
  the edge (`excludedPaths`), so Muse can pull and push metrics
  without a browser session. The app authorizes wealth routes
  itself: every read and write accepts **either** the Easy Auth
  principal header (`X-MS-CLIENT-PRINCIPAL`, injected by ACA for an
  Entra-authenticated browser — the SPA path) **or** a valid
  `X-API-Key` matching `ZUG_DEVS_AGENT_API_KEY` (the agent client path — Muse, distinct from Entra human auth; read +
  write). Neither → 401.
- Principal-header trust is gated behind
  `ZUG_TRUST_EASY_AUTH_HEADERS=true`, set only in the ACA
  environment. The header is trustworthy only because ACA's auth
  sidecar strips/overwrites it at the edge and there is no
  direct-to-container path on ACA external ingress; anywhere else
  (local dev, other hosts) a spoofed header is ignored.
- Gym/food `POST`s keep the API-key-only gate; their reads sit
  behind Easy Auth. Extending the dual-auth pattern to them is a
  small follow-up if Muse needs machine access there.
- Writes **fail closed**: no trusted principal and `ZUG_DEVS_AGENT_API_KEY`
  unset → 503, never silently open.
- Authenticated requests resolve to a `public.app_user` row (Entra
  oid upsert; created on first login, never seeded). API-key
  requests act as the owner named by `ZUG_OWNER_ENTRA_OID` (set it
  in ACA alongside `ZUG_DEVS_AGENT_API_KEY`); unset → 503, never a guessed
  attribution. Raw events/readings are per-user; metric definitions
  are global for now.
- Interactive docs (`/docs`, `/redoc`, `/openapi.json`) are disabled
  when `ZUG_ENV=production` (set by Terraform in ACA); local dev
  keeps them.

### API key hygiene

- Generate 32+ random bytes: `openssl rand -hex 32`.
- Store it in exactly two places: the ACA secret (via Terraform's
  sensitive `zug_devs_agent_api_key` variable, fed from a GitHub secret) and
  Muse's secure vault. Never commit it, never paste it in chat.
- Rotation: generate a new key, update the GitHub secret + Muse
  vault, run the Terraform plan/approve/apply to roll the ACA
  secret, verify a machine read with the new key, done. The old key
  stops working the moment the new revision is live.
- Blast radius of a leak: read + write of metrics (and gym/food
  stub writes) only. It is not an Entra credential and grants no
  Azure access. ACA has no built-in rate limiting on the exempted
  paths; with 256-bit key entropy, brute force is infeasible, and
  rotation is the response to any suspected leak.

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
ZUG_DEVS_AGENT_API_KEY=dev-key uvicorn app.main:app --reload --port 8000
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

Integration tests run against a real ephemeral Postgres (migrations,
upsert idempotency, status derivation, FK/unique behavior) and are
skipped unless `TEST_POSTGRES_URL` points at a throwaway database:

```bash
TEST_POSTGRES_URL=postgresql://postgres@localhost:5432/zug_test \
    pytest -m integration
```

CI runs them against a postgres service container.

## Roadmap

1. **Gym** (first): today's brief — next workout in the Leg → Chest → Back
   rotation, target weights from last session's "can do", rack heights,
   elliptical — plus a progression view over months. Logging stays
   voice/chat-first through the API; the page earns its place with what a
   notes app cannot show.
2. **Food** (second): inventory counts, running-short warnings, subscription
   cadence. The app shows counts; it never orders anything.
3. **Wealth metrics**: EAV + SCD2 schema in Lakebase — see
   [docs/wealth-schema.md](docs/wealth-schema.md). Raw events/readings
   stored, judgments derived; `in_paper` keeps long-window cadence
   rows app-only. This repo is public: real definitions/targets
   live only in the database, seeded privately at deploy time;
   source contains schema + generic invented sample data only.
   Real values go only into paid Lakebase, never Free Edition
   (training-on-data clause).
4. Later modules as they earn their place.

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

## License

Code MIT; crest and brand assets reserved. See [LICENSE](LICENSE)
and [NOTICE](NOTICE).
