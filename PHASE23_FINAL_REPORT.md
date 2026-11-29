# Phase23 — Actual staging deployment and launch closure

## Dated publication clarification — 2026-11-28 UTC

**Supabase integration is enabled; hosted Auth remains UNVERIFIED.** The subsequent
read-only integration audit confirmed the connector was enabled, but its `list_projects`
request returned `provider_unavailable` with **HTTP502**. No project inventory or successful
project connection was established. This provider failure is not evidence that the
integration is disconnected, and enabling the connector is not proof of working hosted
Auth, JWKS, mail, sessions or application configuration. The enabled connector state was
also confirmed during this documentation clarification; the failed provider request was
not repeated, and no credentials or project resources were retrieved or created.

This dated note supersedes the connector-state descriptions in sections1,2 and7 below,
including the original "disconnected" entries and any resulting reconnection instruction.
Those statements and all original Phase23 evidence are retained unchanged as the earlier
snapshot, not current connection guidance. The report's original preservation counts and
"only two files added" statements describe that original phase, not this later
four-document publication clarification. GitHub access was already working; no
reconnection or new resource is needed merely to correct this record. Staging remains
**A. BLOCKED**; no hosted verification or deployment is claimed or authorized by this note.

## Status: A. BLOCKED — credentials or access missing.

**No staging deployment was created. Deployment URL: NONE. Hosted authentication: UNVERIFIED. Hosted database: NOT CONNECTED.** No provider resource, account, billing, message send, migration or deployment was initiated. GitHub repository reads work; that is not hosting authorization.

The user explicitly requires separate authorization to stage/commit/push/deploy. None was supplied. This phase therefore finishes provider-specific preparation and the exact owner handoff, rather than misrepresenting the existing local preview as staging. **No previous local suites, build, database drill or Lighthouse audit were repeated.**

## 1. Inspection and access actually checked

- Current branch: `arena/ba4a3330-fixnear`; HEAD `b34d9c9bbbf8acccf499d792960f70fd435cd10d`.
- Initial full Git status: **219 entries**, staged0; **454 existing files hashed** before edits. Read `PHASE22_FINAL_REPORT.md`; inspected all existing `deploy/staging/` Dockerfiles/Compose/entrypoints/env/monitoring templates, root/frontend env examples, production guards, package/start commands, health/rate middleware, database engine/Alembic environment and migration compatibility/head.
- Read-only `gh api repos/cybervault-Hacky/fixnear` succeeds. Repository reports read/push/admin permissions; no write was performed. GitHub deployments, environments and checks on the base HEAD return empty lists. Actions secret-name/variable-name reads are unavailable with current access: **unknown**, not proof of absence. No secret values were requested/output.
- `git ls-remote --heads origin refs/heads/arena/ba4a3330-fixnear` returns no branch. **The current working-tree application is not published on this remote branch.** Deploying `main` or the base HEAD would omit accumulated fixes/new migrations/configuration. Do not do that as a shortcut.
- Presence-only inspection: no Render/Netlify/Neon/Supabase/Redis/storage/API deployment credentials or application URLs in the checked process environment; no root `.env`, frontend runtime env files or checked provider CLI configuration files. GitHub auth is present and working. Do not infer the owner has no external accounts.
- Connector lookup: Netlify/Render/Neon/GitHub connector tools unsupported here; Supabase **disconnected**. GitHub CLI access remains usable. No hosting integration was demonstrated. Docker/Podman/provider CLIs/socket are absent.
- Sandbox command egress permits GitHub/npm/PyPI, **not** Render/Neon/Supabase/Upstash application endpoints. Public documentation retrieval worked; that is not authenticated provider connectivity. Future deployment/database/browser acceptance needs an authorized execution environment with the required network access, or suitable enabled connectors.

Evidence: `/tmp/phase23/{status-before.txt,baseline.json,access-presence.json,github-readonly-inventory.json,remote-branch.txt}`. These temporary files contain presence/results, not credential values. No unrelated work was overwritten.

## 2. Selected simple architecture — proposed, not provisioned

```text
Browser --HTTPS--> Render Node web service (Next.js + same-origin BFF)
                           |--HTTPS--> Supabase Auth
                           `--HTTPS--> Render Python web service (FastAPI)
                                                 |--verified TLS--> Neon PostgreSQL
                                                 `--verified TLS--> Upstash Redis TCP
```

| Component                   | Selection and compatibility decision                                                                                                                                                                                                                                                                                                                                                      | Actual account/connection                            |
| --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Frontend                    | **Render native Node web service**, full Next16 App Router/BFF; not a static export. Reuses `next build`/`next start`, no adapter/new dependency. Native Next deployment is documented by Render.                                                                                                                                                                                         | None supplied; NOT CREATED                           |
| Backend                     | **Render native Python web service**, FastAPI/Uvicorn, one process, dynamic `$PORT`, existing production startup guard. Initial proposed region Singapore, subject to actual account/provider availability.                                                                                                                                                                               | None supplied; NOT CREATED                           |
| Database                    | **Neon dedicated new staging project/database**, PostgreSQL17 preferred to match existing verified major. Direct TLS endpoint for initial single-instance runtime **and** migrations; SQLAlchemy pool2/overflow0. Avoid introducing PgBouncer incompatibility with current session `options`/UTC/timeouts; Neon documents transaction-pooler session-state limitations. No driver switch. | None supplied; NOT CREATED / UNVERIFIED              |
| Authentication              | **Dedicated Supabase Auth staging project**, not a new auth implementation. Same project issuer/JWKS/public key on frontend/backend, code-bearing templates. Supabase's bundled Postgres is Auth infrastructure, not a second application database to migrate.                                                                                                                            | Connector disconnected; UNVERIFIED                   |
| Redis                       | **Upstash native TLS Redis TCP**, not REST. Required by existing `APP_ENV=production` validation/startup ping and atomic Lua limiter; not an optional new cache/worker. Verify actual EVAL/INCR/EXPIRE/expiry behavior before acceptance.                                                                                                                                                 | None supplied; NOT CREATED / UNVERIFIED              |
| Private storage/scanner     | **No active storage service in initial staging scope.** Supabase private Storage is the candidate only if later approved; no production adapter or real scanner is implemented/accepted here. Credentials alone cannot enable uploads.                                                                                                                                                    | No approval/configuration; disabled                  |
| Notifications/payments/maps | No new provider. In-app persistence only; external delivery/simulation workers off; Phase13 parked; public map key not configured.                                                                                                                                                                                                                                                        | Excluded; no real send/transaction/map-provider test |

**Netlify evaluated, not rejected as incompatible:** its official Next.js support uses OpenNext/functions/edge integration. This app already has a working native Next server shape; choosing Render for both processes avoids introducing another runtime adapter/account into this first staging attempt. A future authorized Netlify deployment would need its own effective-origin/CSRF/cookie/adapter acceptance, not just a static publish directory. No Netlify configuration or extra provider dependency was added.

Primary compatibility sources: [Render Next.js](https://render.com/docs/deploy-nextjs-app), [FastAPI](https://render.com/docs/deploy-fastapi), [native monorepo access](https://render.com/docs/monorepo-support), [Blueprint reference](https://render.com/docs/blueprint-spec), [Neon pooling](https://neon.com/docs/connect/connection-pooling), [Netlify Next.js](https://docs.netlify.com/build/frameworks/framework-setup-guides/nextjs/overview/), [Upstash native protocol compatibility](https://upstash.com/docs/redis/overall/rediscompatibility). Documentation compatibility is **not** proof this exact artifact has run on those providers.

## 3. Configuration completed in this checkout

New **`deploy/render/render.yaml`**:

- Two explicitly **free** native web services, fixed current branch, manual automatic-deploy trigger `off`, Singapore selection. No database/bucket/Redis/worker/preview/billing resource provisioner.
- Exact component root directories, existing fail-closed entrypoints, mandatory private `sync:false` inputs rather than fake URLs/secrets, explicit runtime patch selections required from owner.
- Frontend build `npm ci --include=dev && npm run build`; runtime `sh ../deploy/staging/frontend-entrypoint.sh node node_modules/next/dist/bin/next start --hostname 0.0.0.0 --port "$PORT"`.
- Backend build `python -m pip install --disable-pip-version-check -r requirements.txt`; runtime `sh ../deploy/staging/backend-entrypoint.sh python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --no-proxy-headers --no-access-log`.
- Backend health `/api/v1/ready` checks database, revision0018 and Redis; frontend `/` checks shell reachability **only**, not Auth/catalog readiness. Render health Host is its assigned domain (or a verified custom domain); include the actual probe host in the exact allowlist.
- Production env/secure cookies/exact CORS/origin handling and safe logging/error handlers are reused, not weakened. Media/scanner/cleanup disabled. No migration-role credential in web service and **no migration on every worker start**.
- No `preDeployCommand`: free Render web services do not support it. Owner runs the separate one-off approved migration session below before opening the API.

**Important:** creating/syncing a Blueprint can perform the initial creation/deploy even with automatic deploys off. **Do not apply this file without explicit authorization.** Free compute does not guarantee absence of all account-level usage charges if billing is enabled. Actual service names/domains may differ or be unavailable. Do not assume proposed names are reserved URLs. YAML has not been submitted to Render for validation.

No application, migration, dependency, test, Phase13 or Phase14 file changed. Existing Compose/Docker path remains untouched; Docker acceptance remains NOT RUN, but Docker is not required for this selected native deployment path.

## 4. Exact account-owner handoff — execution order, not a new roadmap

### 1. Authorize and publish the actual artifact

Owner must explicitly authorize **which current-branch snapshot may be staged/committed/pushed**, free resource creation, synthetic Auth mail/requests, and manual staging deployment. Approve a budget separately before any paid resource/card/upgrade. No such authorization is inferred here. Do not publish filled env files, dumps, test traces or account credentials.

After approval, publish only this session's current branch and record its resulting artifact commit; no branch switch. The owner must review the substantial inherited work before authorizing its publication. Provider configuration must point at that reviewed commit/branch, **not today's unchanged base HEAD**. Connect the owner-controlled Render GitHub integration to this repository through the provider dashboard. Never send a GitHub token in chat.

### 2. Owner creates dedicated non-production data/Auth/Redis resources

Only after resource authorization:

- Neon: create a **new isolated staging project/database**, preferably PG17 in a region close to the two services. Do not branch/copy production data. Create separate migration-owner and least-privileged application LOGIN roles; application role must not inherit owner/`neon_superuser`/DDL privileges. Use private password entry/vault, never passwords in SQL committed to Git.
- Copy the **direct** Neon endpoint privately. Adapt scheme to `postgresql+psycopg`; percent-encode credentials; require `sslmode=verify-full` and the approved trust store, e.g. `sslrootcert=/etc/ssl/certs/ca-certificates.crt` **only after confirming that CA file exists on the native host**. Keep `channel_binding=require` if supported/approved. Do not copy `sslmode=require` as a verification substitute or use `-pooler` without a compatibility test. Existing guard needs a strong password of at least24 characters and8 distinct characters.
- Supabase: create/select an **authorized dedicated staging** project; connect it in Arena if agent-side connector use is desired. Configure email confirmation, exact real Site URL/origins, and signup/recovery email templates containing `{{ .Token }}`. No OAuth/PKCE/magic-link callback is implemented/claimed. Copy project URL, issuer `/auth/v1`, JWKS `/auth/v1/.well-known/jwks.json` and **public** anon/publishable key privately; never service-role/secret key in frontend config.
- Supabase built-in mail is limited to project-team addresses and currently2 messages/hour; use genuinely approved controlled inboxes within those limits, or explicitly approve custom SMTP/domain/provider costs/sends for a full matrix. Do not disable email confirmation to work around delivery. Source: [Supabase SMTP restrictions](https://supabase.com/docs/guides/auth/auth-smtp).
- Upstash: create an authorized free TLS Redis database; obtain the **native `rediss://` URL**, not the REST HTTPS URL/token. Keep TLS certificate verification/default CA enabled, strong private credential and no query-string bypass. Application requires PING and Lua atomic increment/expiry; owner must verify actual service behavior/limits. No worker or notification adapter is enabled by this.

### 3. Set actual URLs/environment privately; do not deploy placeholders

Let **F** be the actual assigned frontend **HTTPS origin**, **B** the backend HTTPS origin, **S** the Supabase project HTTPS origin. These are notation, **not literal values to enter**. Set exact domain names from the owner dashboard, no localhost/internal HTTP/wildcards. If creating a service allocates its URL only during initial deployment, the first guarded attempt may fail until values are corrected; a failed attempt is not a working deployment.

| Target            | Actual private-dashboard configuration required                                                                                                                                                                                                                                                                                    |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend          | `NODE_VERSION` exact reviewed Node22 patch (>=22.13); `NODE_ENV=production`; `FRONTEND_URL=F`; `FIXNEAR_ALLOWED_HOSTS` = F's exact authority (required build **and** runtime); `FIXNEAR_API_BASE_URL=B` **without** `/api/v1`; `SUPABASE_URL=S`; `SUPABASE_ANON_KEY` = genuine public key. Keep `NEXT_PUBLIC_MAPTILER_KEY` absent. |
| Backend           | `PYTHON_VERSION` exact reviewed released Python3.11 patch; `APP_ENV=production`; `FRONTEND_URL=F`; `BACKEND_URL=B`; `BACKEND_ALLOWED_HOSTS` JSON list of B/probe exact hostnames, no wildcard; `CORS_ORIGINS` JSON list containing only F.                                                                                         |
| Backend data/Auth | `DATABASE_URL` runtime direct-Neon role only; pool2/overflow0/timeout5 (prepared); `SUPABASE_URL=S`; `SUPABASE_JWT_ISSUER=S/auth/v1`; `SUPABASE_JWKS_URL=S/auth/v1/.well-known/jwks.json`; audience `authenticated`; authenticated `RATE_LIMIT_REDIS_URL`; limiter true. No `ALEMBIC_DATABASE_URL` in web service.                 |
| Safety            | `STORAGE_PROVIDER=disabled`, `STORAGE_SCANNER_MODE=disabled`, `STORAGE_CLEANUP_ENABLED=false`, INFO logging, no mock webhook secret, no external notification worker/provider. Leave `RATE_LIMIT_TRUSTED_PROXIES=[]` until exact peers/header trust are proven.                                                                    |

Runtime versions require an explicit owner choice rather than silently accepting Render's current Node/Python major defaults; record selected versions/build artifact. Existing Python requirements are ranges, not a production lock. Native provider build and dependency/security review remain unverified. See [Node](https://render.com/docs/node-version), [Python](https://render.com/docs/python-version).

**HTTPS/proxy acceptance is not pre-solved:** `FIXNEAR_TRUST_PROXY_HEADERS=false` is deliberately preserved. The BFF compares mutation Origin to effective request scheme/host. If Render's HTTPS termination makes Next observe HTTP, BFF mutations may fail403. Before changing that flag, prove the actual edge overwrites **both** forwarded host/protocol with single validated values and cannot be bypassed/spoofed; then separately authorize/test the change on the real target. Never disable CSRF or use wildcard hosts/blanket proxy trust to make a test pass. Backend retains peer IPs with `--no-proxy-headers`; BFF/network buckets are not proven per-browser abuse protection. Edge per-client auth limits, target privacy/isolation and spoof-header tests remain acceptance gates, not completed configuration.

Use managed HTTPS endpoints; no browser-facing localhost calls. Browser calls stay relative `/api/auth/*` and `/api/backend/v1/*`; only Next calls B server-side. Confirm actual Secure/HttpOnly/Strict/__Host- auth cookies/path/no-Domain over HTTPS and reject wrong Origin/CSRF/host. Do not assume CORS hides a public API or proves backend isolation. Configure authorized test access/edge restrictions and a restricted owner log/incident receiver before accepting staging.

### 4. Fresh hosted migration — owner-controlled session, never a web worker

**NOT EXECUTED.** Dedicated fresh staging DB only. Private session injects the full backend production environment from above but with **only the migration-role `DATABASE_URL`**, no runtime role/DDL credential sharing. Use the reviewed artifact and compatible client tools. Guard runs before Alembic; it needs valid shape for the other required fields too. Do not print env/URLs or enable SQL/shell tracing.

```sh
# backend/ in the authorized migration execution environment
python -m app.core.production
python -m alembic current
python -m alembic heads
python -m alembic history
# STOP: owner confirms the new database is empty and belongs to this staging project.
# Only after explicit migration authorization:
python -m alembic upgrade head
python -m alembic current
# Expected exactly: 0018_operations_boolean_default (head).
# Approved repeat is a no-op, not a fresh-database substitute:
python -m alembic upgrade head
```

Before upgrade, inspect `pg_tables` for non-system tables and verify database identity through the private console. If any existing user schema/data or unexpected revision appears, **stop** for backup/drift/owner review—no drop/reset/downgrade/stamp/model-create workaround. Preserve the documented0007 Boolean correction +0018 compatibility history; no migration changes in Phase23. `docs/MIGRATION_COMPATIBILITY.md` is authoritative for already-installed databases.

After migration, qualified DB owner grants the runtime role only required CONNECT/schema USAGE/table DML/sequence privileges (matching existing services), **SELECT-only on `alembic_version`**, no schema CREATE/ownership/role inheritance; default privileges must cover later reviewed migrations without granting DDL. Confirm effective privileges, including PUBLIC/inherited roles, not just role names.

Record actual database verification, **not done here**:

| Required hosted check     | Exact evidence to collect                                                                                                                                                                                                                                                                                                         |
| ------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fresh/current/constraints | New target initially empty; upgrade and current exactly0018; inspect required FK/unique/check/default/index validity, including Boolean false default and true/false preservation on any approved incremental rehearsal. No point-in-time local result substituted.                                                               |
| Connection/TLS/UTC        | Via actual **runtime app engine**, `SELECT current_database(), current_user`, `SHOW timezone` = UTC, approved15s statement/5s lock timeout, `pg_stat_ssl` confirms SSL. Verify certificate/hostname with verify-full, not SSL-presence alone.                                                                                     |
| Pool/transaction          | App instance single worker, pool2/overflow0; actual repeated/parallel synthetic workflow and interrupted mutation leave no duplicate/partial booking/history. Validate rejection/rollback via approved synthetic data, not destructive existing-user tests. Confirm connection budget including readiness and migration sessions. |
| Privileges                | Runtime can perform authorized workflow DML but cannot create/drop/alter application objects or mutate revision metadata; migration role absent from web env.                                                                                                                                                                     |
| Health/recovery           | Real `/api/v1/ready`200, catalog six services and anonymous private401; isolated authorized backup/restore/checkpoint and support/incident receiver. Existing local backup is not hosted recovery.                                                                                                                                |

Do **not** point guarded local fixture suites at Neon or remove their socket-only safety checks. Run actual synthetic hosted smoke through the deployed application and a separately approved DB verification session.

### 5. Manual deploy and immediate hosted smoke

After prerequisites/authorization, owner imports `deploy/render/render.yaml` using Render's custom Blueprint path (or enters exactly its settings manually), **reviews free plans and all values before applying**, keeps auto-deploy/automatic previews off, and records actual service IDs/URLs/artifact. Alternatively copy settings without applying a Blueprint until ready; importing is not a harmless dry-run. Inspect actual build/start/redacted logs. Migrate first in the separate session; start API, require ready200, then verify frontend/BFF/Auth over real HTTPS. No paid upgrade for OOM/cold start without separate budget authorization. Health success alone cannot select status C.

## 5. Complete hosted smoke-test disposition

**All rows below: BLOCKED / NOT RUN — no actual deployed target, DB or Auth project.** There are no invented synthetic accounts, records, successful requests or deployment URLs. Phase22 fixture results are not copied here as staging results.

| Actor / required test                                                                      | Status                                    |
| ------------------------------------------------------------------------------------------ | ----------------------------------------- |
| Customer homepage/services, six real catalog categories, safe disconnected state           | BLOCKED / NOT RUN                         |
| Customer registration/email-code verification/login/session expiry-refresh/logout/recovery | BLOCKED / NOT RUN; hosted Auth UNVERIFIED |
| Customer booking create/cancel/dedup and own-record isolation                              | BLOCKED / NOT RUN                         |
| Technician discovery/coverage, no invented availability or unrelated precise address       | BLOCKED / NOT RUN                         |
| Customer current quote approval/rejection/stale revision and ordered workflow              | BLOCKED / NOT RUN                         |
| Customer dashboard/support, customer-visible replies vs private staff notes                | BLOCKED / NOT RUN                         |
| Technician registration/pending status/verification; no self-approval                      | BLOCKED / NOT RUN                         |
| Technician skills/coverage/eligible assignment/accept-reject/conflict                      | BLOCKED / NOT RUN                         |
| Technician booking status/quote ordering/suspension/reassignment/private access loss       | BLOCKED / NOT RUN                         |
| Admin login and auditable qualified-owner initial admin provisioning                       | BLOCKED / NOT RUN                         |
| Admin technician review/booking/support management/meaningful reason/audit                 | BLOCKED / NOT RUN                         |
| Anonymous/customer/tech/admin A/B isolation, forged claims, final active admin             | BLOCKED / NOT RUN                         |
| HTTPS secure cookies/exact Origin-CSRF/host/forwarded spoof rejection                      | BLOCKED / NOT RUN                         |
| Runtime DB/constraints/transactions/pool/UTC, Redis/outage/redacted logs/recovery          | BLOCKED / NOT RUN                         |

Use only approved controlled test inboxes/accounts and synthetic records; provision first admin through the existing documented approved/audited mechanism, never client metadata. Run the matrix in `docs/MVP_RELEASE_CHECKLIST.md` against actual URLs, retaining safe request IDs/expected+actual outcomes. Do not declare verified after testing the landing page alone.

### Safe feature restrictions

- **Uploads:** disabled in prepared production configuration; no actual storage/scanner accepted. No public bucket/local ephemeral file/chat/email workaround, no identity-document collection.
- **External notifications:** no SMS/email/push worker configured; in-app only. Supabase test Auth mail is separate and needs explicit authorized recipients/sends. No production simulation worker.
- **Payments:** Phase13 parked; no capture/refund/commission/payout/settlement/ledger operations. Refund review is not execution. Do not advertise illustrative demos/earnings as live.
- **Live location/maps:** public map key absent, but **that does not disable the existing booking location endpoints or browser GPS controls**. There is no verified global location-off env switch. Restrict staging to approved synthetic accounts, deny browser geolocation permission and do not submit real coordinates; operator must enforce test access and restrict location routes at an approved edge if needed before exposing them. No live-location configuration/retention/privacy acceptance is claimed; no Phase14 redesign or new toggle introduced.
- No real customers/technician visits/service guarantees. Six categories, limited Pune scope only after genuine coverage and appropriate adult/professional service/legal/privacy/finance/safety approval; none supplied here.

## 6. Cost estimate before any billing authorization

USD estimates, excluding tax/FX/domain/SMTP/monitoring/backup/egress/build overages. Public price pages fetched for this preparation; **account-owner dashboard terms/availability must be checked again before approval**. No subscription, payment method, paid resource or spend commitment enabled here.

| Service                                                        | Free synthetic-staging option                                                                                                                                                                                                                         | Paid reference, **not authorized**                                                                                                                                                                    |
| -------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Render frontend + API                                          | Each web service has a $0 free compute option. Both share **750 running instance-hours/workspace/month**, spin down after15 idle minutes, have cold starts/ephemeral files and usage limits. Two continuously running services exceed this allowance. | Current smallest paid compute $7/service/month → **$14/month compute** for two; $0 Hobby workspace vs optional $25/month Pro. Native512MB capacity remains unverified; no promise this size suffices. |
| Neon                                                           | $0 free: currently100 CU-hours/month/project and1GB/project; dedicated staging only, quota/scale-to-zero constraints                                                                                                                                  | Launch $0.106/CU-hour +$0.35/GB-month, plus applicable history/transfer/branch costs. Illustrative continuously active0.25CU ×720h ×$0.106 +1GB ≈ **$19.43/month**, not a quote.                      |
| Supabase Auth                                                  | $0 Free,2 active projects, pauses after1 inactive week; restricted default mail as above                                                                                                                                                              | Pro from **$25/month**, extra resources/SMTP can cost more. Not selected automatically.                                                                                                               |
| Upstash Redis                                                  | $0 free,1 database,250MB/500K commands monthly within stated limits; native TLS credentials required                                                                                                                                                  | PAYG **$0.20/100K commands** plus storage; fixed plans from$10/month. Adding a card can upgrade Free to PAYG: do not add one without approval.                                                        |
| Storage/scanner/external notification/domain/monitoring/backup | No new service provisioned; no current incremental purchased service                                                                                                                                                                                  | Not estimated as “free production”: outside initial enabled scope or requires an owner-approved quote/configuration. A custom SMTP/domain may be necessary for complete Auth smoke.                   |

**Initial short-window synthetic staging may cost $0 within all quotas**, not guaranteed always-on availability and not pilot infrastructure. **Illustrative paid two-service compute + free dependencies starts around$14/month**; with the above continuous Neon example and Supabase Pro, around$58.43/month **before** Redis/mail/backups/monitoring/domain/overages/taxes and any required capacity increase. These are optional budgeting scenarios, not an order or approved plan.

Watch readiness polling: `/api/v1/ready` queries PG and uses Redis limiter operations, and surrounding middleware also hits limiter buckets. Frequent provider probes may prevent Neon scale-to-zero and consume Redis/compute quotas even with no users. Inspect actual cadence/usage; do not bypass readiness/rate/security checks, fabricate a healthy response, or use keep-alive pings to evade free-tier restrictions. Choose an approved budget or short test window instead.

Official prices/limits: [Render pricing](https://render.com/pricing), [Render Free](https://render.com/docs/free), [Neon pricing](https://neon.com/pricing), [Supabase pricing](https://supabase.com/pricing), [Upstash pricing](https://upstash.com/pricing/redis). [Render HTTP health checks](https://render.com/docs/health-checks) and [Blueprint paid-only pre-deploy](https://render.com/docs/blueprint-spec) informed the configuration. No third-party estimate substituted for these primary pages.

## 7. Outstanding blockers and exact next action

1. **Explicit publication/resource/deployment authorization is missing.** Current branch is not on origin; current app fixes are uncommitted/unpublished. No provider should build the old snapshot.
2. **Owner-controlled Render, Neon, Supabase and native TLS Redis access/configuration is missing.** Supabase connector is disconnected. GitHub auth does not supply these.
3. **Authorized provider network/execution path is missing here.** Owner can execute in the provider dashboard and an approved network, or enable an appropriate connector/execution environment; do not tunnel around sandbox restrictions.
4. Actual target URL/CA/proxy/CSRF/edge abuse/access restrictions, migration/runtime permissions, Auth delivery, complete smoke, monitoring and hosted recovery remain **unverified**, not local code failures to “fix” speculatively.
5. Real supervised-pilot staffing/contracts/privacy/offline-finance/warranty/safety/adult/professional approval remains absent. Staging verification alone would not grant pilot authority.

**Exact next action:** the authorized account owner should approve the reviewed current-branch publication + **free-tier synthetic staging resource creation/manual deployment** (no billing), connect/configure the listed accounts privately, and follow section4 in order. Share only actual non-secret service/project identifiers and URLs for verification; inject secret values through provider dashboards/vault, never chat or Git. Then the next work is actual provider execution and the hosted smoke matrix—not another local regression cycle or feature phase.

Until that happens, status remains **A. BLOCKED — credentials or access missing.**

## 8. New-file validation and final preservation

Only two files added:

1. `deploy/render/render.yaml` — provider-specific native staging configuration, not applied.
2. `PHASE23_FINAL_REPORT.md` — actual access/deployment disposition, configuration/owner steps/costs/smoke results.

**Validation performed:** new YAML parses; static assertions verify two free/manual services, current branch, required private inputs, exact existing entrypoint paths, dynamic ports, no localhost URLs, no worker/DDL credential/automatic migration, fail-closed safety settings and no extra resource definitions. `sh -n -c` passes for both build/start command strings. Prettier passes for these two owned files. This is configuration validation only, **not Render schema acceptance, a build, deployment or hosted smoke**.

```sh
frontend/node_modules/.bin/prettier --check deploy/render/render.yaml PHASE23_FINAL_REPORT.md
# Native YAML/safety/path assertions used temporary PyYAML tooling only;
# shell commands were parsed with sh -n, never executed as deployments.
```

**Not repeated:** previous backend/API/browser/PostgreSQL/Lighthouse/build/formatting suites. No product code changed to require their rerun. Existing Phase22 evidence remains historical, not new Phase23 testing. No formatting cleanup of inherited files.

**Preservation PASS:** all **454/454 initial files byte-identical**,0 changed,0 missing; all219 initial full status entries retained, final221 entries, staged0. Branch/HEAD unchanged. Existing modified/untracked/deleted work, all migrations and parked Phase13/Phase14 source untouched. No reset/clean/stash/discard/switch/stage/commit/push/deploy/resource creation/billing occurred. No server or provider process started for Phase23.

Temporary final evidence: `/tmp/phase23/config-validation.json`, `preservation.json`, `status-final.txt`. No secret-bearing env file, generated artifact or dataset added to Git.
