# Architecture — ACA + paid Lakebase (decided 2026-12-25)

Target architecture for The Zug Devs platform. Everything lives in one
Azure subscription (pay-as-you-go), provisioned by Terraform in
[zug-devs-infra](https://github.com/the-zug-devs/zug-devs-infra) through
a plan → show → approve → apply flow. Nothing here is applied yet; this
document records the decision and the reasoning so it is not relitigated.

## Diagram

```mermaid
flowchart LR
    subgraph GH["GitHub (the-zug-devs)"]
        HQ["zug-devs-hq<br/>FastAPI + React"]
        INFRA["zug-devs-infra<br/>Terraform"]
        GHA["GitHub Actions<br/>CI / deploy / plan-approve-apply"]
    end

    subgraph AZ["Azure subscription (pay-as-you-go, centralus)"]
        subgraph RG["rg-zug-devs"]
            ACA["Azure Container Apps<br/>zug-devs-hq-prd + zug-devs-hq-dev<br/>0.25 vCPU / 0.5 GiB, min replicas 0"]
            KV["Azure Key Vault<br/>per-env secrets, RBAC"]
            LOG["Log Analytics"]
            DBW["Azure Databricks workspace<br/>(Premium)"]
            LB[("Paid Lakebase<br/>production branch (real data)<br/>dev branch (prod clone, private staging)")]
            STATE[("ADLS Gen2 storage<br/>tfstate + data containers<br/>outside Terraform")]
        end
    end

    HQ -->|build image, push GHCR| GHA
    GHA -->|az containerapp update| ACA
    GHA -->|alembic upgrade head| LB
    INFRA --> GHA
    GHA -->|terraform apply, approved plan| RG
    ACA -->|SP OAuth: 60-min Lakebase credentials minted per connection| LB
    ACA -->|managed identity, Secrets User| KV
    ACA --> LOG
    DBW --- LB
```

## Where each piece runs, and why

| Piece | Host | Why |
|---|---|---|
| App (FastAPI + React, one container) | Azure Container Apps, Consumption | True scale-to-zero; monthly free grant covers a personal app |
| Database | Paid Lakebase in Azure Databricks (Premium) | Postgres, scale-to-zero, branching; paid tiers exclude training on customer data |
| Infrastructure | Terraform in zug-devs-infra | Plan → show → approve → apply; state in ADLS Gen2, outside Terraform |
| Images | GHCR | Free for public packages; no ACR cost |
| Secrets | Azure Key Vault (Standard, RBAC), referenced by the Container App via managed identity | Databricks service-principal OAuth secret (`DATABRICKS_CLIENT_SECRET`), `ZUG_DEVS_AGENT_API_KEY`, Entra client secret; versionless references; writes fail closed until set |
| Human auth | ACA Easy Auth (Entra ID), decided 2026-12-25 | Browser surface Entra-gated, only the owner's account assigned; `/api/wealth/*` + `/api/health` exempted at the edge |
| Agent auth | API key (`X-API-Key` header, `ZUG_DEVS_AGENT_API_KEY` env) | The agent client credential (Muse) — distinct from Entra human auth; reads + writes wealth metrics; app accepts principal header OR key on wealth routes |

## Environments: prod + dev

Two Container Apps in one ACA environment, same image, identical env
var names (the Lakebase service-principal set below,
`ZUG_DEVS_AGENT_API_KEY`), told
apart by `ZUG_DEVS_ENVIRONMENT=prd|dev` — the UI badges dev. Dev is
**private staging**: its Lakebase branch is a copy-on-write clone of
production, reset from parent (Lakebase App UI; no CLI/API reset) to
refresh, so changes are proven against real data before prod. That
means dev contains real data — Entra-gated like prod, but never
demo, screenshot, or share it. Per-env secrets
(`databricks-client-secret-dev`, `zug-devs-agent-api-key-dev`; prod pair ends `-prd`), a
per-environment Databricks service principal (`zug-devs-app-prd` /
`zug-devs-app-dev`, Terraform-managed in zug-devs-infra), and a
distinct dev agent key keep dev access from implying prod access.
Two Key Vaults, one per environment (`kv-zug-devs-prd` /
`kv-zug-devs-dev`): RBAC is vault-scoped (no per-secret RBAC),
so separate vaults make it a real boundary — each app identity
reads only its own vault, and the shared Entra client secret is
stored as a copy in both. Documented in zug-devs-infra
`terraform/keyvault.tf` + `terraform/dev.tf`.

## Database auth: service-principal OAuth

No connection string and no native Postgres password anywhere in
deployed environments. Each app authenticates to Lakebase as its
own Databricks service principal (`zug-devs-app-prd` /
`zug-devs-app-dev`, workspace-access entitlement only,
Terraform-managed in zug-devs-infra
`terraform/databricks_service_principals.tf`). Terraform sets
`DATABRICKS_HOST`, `DATABRICKS_CLIENT_ID`,
`LAKEBASE_ENDPOINT_RESOURCE_NAME`, `PGHOST`, `PGUSER` (the client
ID) and `PGDATABASE=databricks_postgres` as plain env, and
`DATABRICKS_CLIENT_SECRET` as a Key Vault reference. The app
(`app/db.py`) mints a fresh 60-minute Lakebase database
credential on every new physical connection (SQLAlchemy
`do_connect` hook) and recycles pooled connections at 45
minutes. Alembic uses the same engine factory, so migrations
mint credentials too. A static `LAKEBASE_DATABASE_URL` is
accepted only for local/CI ephemeral Postgres; partial
service-principal env fails closed.

The SP secret is Terraform-generated (365-day lifetime), so it
exists in Databricks, Terraform state (private, Entra-auth-only
container), the encrypted 1-day plan artifact, the environment's
Key Vault, and the Container App secret env — never in source,
variables, outputs, or chat. Rotate before expiry by bumping
`databricks_service_principal_secret_rotation_id` in
zug-devs-infra and applying.

One-time manual step after the first `enable_lakebase` apply, per
branch in the Lakebase SQL editor (prod branch gets the prd
client ID, dev branch the dev one; IDs are Terraform outputs):

```sql
CREATE EXTENSION IF NOT EXISTS databricks_auth;
SELECT databricks_create_role('<client-id>', 'SERVICE_PRINCIPAL');
GRANT CONNECT ON DATABASE databricks_postgres TO "<client-id>";
GRANT USAGE, CREATE ON SCHEMA public TO "<client-id>";
-- plus table/sequence grants for app-owned schemas, or run
-- migrations as the SP so it owns what it creates.
```

## Cost at personal scale

| Item | Expected |
|---|---|
| Container Apps | ~$0 — inside the free grant (180k vCPU-s, 360k GiB-s, 2M requests/month), zero replicas when idle |
| Paid Lakebase | Pennies to a few dollars/month — compute scales to zero, data is megabytes |
| Azure Databricks workspace | $0 idle with `no_public_ip=false`; the SCC default auto-created a ~$36/month NAT gateway (Dec 2026 actuals) — see zug-devs-infra `docs/databricks-workspace-recreation.md` |
| Log Analytics | Near zero at personal log volume, 31-day retention, daily ingestion cap |
| Key Vault | ~$0 — $0.03/10k operations, no base fee |
| Dev environment | ~$0 idle — second scale-to-zero app + dev Lakebase branch at 0.5 CU/60s suspend |
| State storage | Pennies/year |
| **Total** | **Likely under $5/month** |

## Privacy rationale: no training on personal data

Databricks Free Edition reserves the right to train on workspace data.
That is acceptable for throwaway experiments and unacceptable for real
wealth, weight, and resting-heart-rate values. Paid Databricks tiers
and paid Azure services contractually exclude training on customer
data. Therefore:

- Real personal data lives only in paid Lakebase (and the existing
  sheet until migration).
- Free Edition remains a sandbox for experiments with data nobody
  cares about. The Databricks bundle in this repo (`databricks.yml`,
  `app.yaml`) is kept as that experiment, marked experimental — it is
  not the production deploy path.

## Why not Databricks Apps for the app tier

Databricks Apps has **no idle auto-stop** for code-first apps. An app
bills per hour while Running (Medium = 0.5 DBU/hour); left on, an idle
Medium app costs roughly **$150/month** for an empty shell. Free
Edition's 24-hour auto-stop is a quota mechanism, not a paid-tier
feature.

Scale-to-zero for Apps exists today only in Beta for **Genie App
Builder** micro-apps (generated apps in App Spaces, announced at
Data + AI Summit 2026, Beta September 2026). Code-first apps deployed
from Git cannot use it, and no price or migration path is published.

ACA gives the same container true scale-to-zero today, at ~$0. The
trade is leaving the Databricks garden for the app tier: no workspace
OAuth, no Unity Catalog identity — auth is Entra Easy Auth in front
of ACA for humans plus the app's own API key for machine access
(decided 2026-12-25; see README "Authentication" and zug-devs-infra
`docs/entra-easy-auth.md`). Lakebase practice,
branching, and the Databricks portfolio story are kept where they
matter: the data tier.

## Migration path if code-first scale-to-zero ships

The app is deliberately portable: standard FastAPI, standard Postgres,
one container. If Databricks extends the micro-app runtime to
code-first apps at a sane price:

1. Redeploy the same image/source as a Databricks App in the existing
   Azure Databricks workspace.
2. Point the app at the same Lakebase (its service principal
   already authenticates there) — no data migration.
3. Retire the Container App in Terraform (one plan/approve/apply).
4. Drop the ACA deploy job; the bundle path already exists.

Estimated effort: an afternoon, mostly verification. Nothing in the
current design blocks it.

## Deploy flow (target)

1. Push to `main` in zug-devs-hq → CI (backend tests + coverage gate,
   front-end tests, typecheck, build). Any failure fails CI; deploy
   does not run.
2. Deploy workflow builds the Docker image, pushes to GHCR, runs
   Alembic migrations against Lakebase, then
   `az containerapp update` rolls the new revision. Terraform owns
   the app's shape and ignores the live image tag, so CI deploys and
   Terraform applies never fight.
3. Infrastructure changes go through zug-devs-infra PRs: plan posted
   for review, merge, approval on the `production` environment, apply
   of that exact saved plan.

## Open items before first deploy

- Bootstrap state storage (`scripts/bootstrap-state.sh`), fill
  `backend.tf`, GitHub OIDC Entra registration (manual trust
  anchor; the Easy Auth registration is Terraform-managed, per
  zug-devs-infra `docs/entra-easy-auth.md`), GitHub variables/secrets,
  `production` environment reviewers.
- Paste workflow files into both repos (the Muse GitHub App has no
  workflows permission).
- Apply Lakebase + service principals (`enable_lakebase`), run the
  one-time Postgres role creation per branch (below), set
  `ZUG_DEVS_AGENT_API_KEY` secrets.
- Branch protection requiring CI checks; enable auto-merge for
  grouped minor/patch Dependabot PRs.
