# AGENTS.md — Zug Devs HQ

## ⛔ HARD RULE — PUBLIC REPO: NOTHING PERSONAL IN SOURCE

**Source code contains NOTHING personal. Ever. No exceptions.**
Real metric definitions, targets, goals, names, cadences, and dates
live **only in the database**, seeded privately at deploy time from
outside this repo — never in migrations, seeds, sample data, tests,
or docs. Migrations are schema-only (zero seed rows). Sample data is
a **generic invented persona only** (made-up names, targets, series
describing nobody). Before every push, grep the tree for personal
terms (family names, real targets/goals, habit specifics, real
dates/values) and confirm zero hits.

Why: in Dec 2026 personal metric definitions were seeded in code in
this public repo and had to be scrubbed, with the repo deleted and
recreated twice to purge history. Do not repeat it. When in doubt,
stop and ask the repo owner before committing.

## This repo is PUBLIC

It is a portfolio piece. **Never commit personal info or anything
sensitive:**

- No real financial or health values, ever.
- No real sample data — sample/seed/test/demo values, dates, and
  series must be entirely invented, never mirroring real history.
- No home addresses or home geography.
- No secrets, credentials, tokens, or connection strings — env vars
  and secret stores only.
- No personal metric definitions, targets, names, or life details
  in source at all: real definitions live only in the database,
  seeded privately at deploy time. Migrations are schema-only;
  sample data is a generic invented persona.
- When in doubt, ask the repo owner before committing.

## Stack

- FastAPI backend (`app/`, modules under `app/modules/`), serving
  `/api/<module>/...` and the built front end.
- React + TypeScript front end (`web/`, Vite, Tailwind, shadcn/ui,
  TanStack Query, react-router, Recharts).
- Lakebase Postgres, one schema per module. SQLAlchemy models are
  the schema source of truth; Alembic migrations run as a deploy
  step, never at app startup. ERD (`docs/erd.md`) is generated —
  regenerate with `make erd`; CI fails on drift.
- Wealth design: definitions read from DB only (none in source);
  raw `metric_event`/`metric_reading` stored,
  judgments derived; `in_paper` boolean; auto-increment bigint PKs.
  See `docs/wealth-schema.md`.

## Tests

- Back end: `python -m pytest tests -q`
- Front end: `cd web && npm test`
- Build: `cd web && npm run build`
- CI must fail on any test failure, front and back.

## Design rules

- Split palette: light "Bavarian Ledger", dark "Verdigris Night".
  Never a dark Ledger variant.
- Red is reserved for behind/negative states only — never primary,
  buttons, or routine actions. Clear green/red semantics both modes.
- No hardcoded colors outside the theme tokens in `web/src/index.css`.

## Repo rules

- Never change the repo description.
- The Muse GitHub App has no workflows permission: do not attempt
  to push `.github/workflows/*`, and never work around it with a
  PAT, SSH key, or `gh auth`. Workflow files are pasted by the repo owner
  in the GitHub UI.
- Terraform lives in `zug-devs-infra`; its gate is plan → owner
  approves → apply that exact plan.
