# Controlled staging deployment guide — Phase21

**PREPARATION ONLY. No deployment authorized or performed. Current decision: A. NOT READY FOR STAGING.** Local tests/preview are not a usable hosted environment. Follow only after an accountable operator explicitly authorizes the target and closes prerequisite gates in `MVP_RELEASE_CHECKLIST.md`.

## Prepared topology and artifacts

Browser → approved HTTPS ingress → Next.js App Router/BFF → approved HTTPS API ingress → FastAPI → PostgreSQL. Redis supplies shared production abuse counters. Supabase supplies Auth. Retain the modular monolith; no microservice/product redesign.

`deploy/staging/compose.yaml` prepares frontend/backend and a separate one-off migration profile. It deliberately publishes **no ports** and provides **no TLS gateway or hosted services**. An approved gateway must join the service network, route frontend:3000 and backend:8000, provide correct TLS/DNS and prevent unauthorized direct/proxy-header bypass. Container-local health traffic may use loopback; browser code must use relative `/api/auth/*` and `/api/backend/v1/*`, never localhost backend URLs.

Frontend calls the configured HTTPS API origin, not the Compose HTTP service name. Backend HTTPS must be reachable from the Next container through the approved gateway/private route and trusted CA. Do not relax the HTTPS guard to make an unconfigured stack work. Keep FIXNEAR_TRUST_PROXY_HEADERS=false unless the edge overwrites single forwarded values and isolates Next from direct access; Next has no peer allowlist. Uvicorn uses --no-proxy-headers to retain real peers for the backend limiter. Configure per-client auth limits at the edge; the BFF network rate gate is not per-browser abuse protection.

Artifacts:

- `backend.Dockerfile`: Python3.11, nonroot UID10001, existing requirements, app/migrations, redacted production guard, Uvicorn on 0.0.0.0:8000 with raw access/proxy logs disabled.
- `frontend.Dockerfile`: Node22.22.3 build/runtime, npm ci and production build, nonroot UID10001, full production guard before start on 0.0.0.0:3000. Only exact host list is a build argument; auth/backend credentials are runtime only. Existing TS-config dependencies are retained, not speculatively pruned.
- Compose drops capabilities, disallows privilege escalation, uses read-only roots/limited tmpfs, mounts an approved PG CA read-only and separates runtime/migration env files. `/api/v1/ready` healthcheck sends the configured valid Host and emits no dependency detail.
- `.dockerignore` excludes local credentials, keys, dumps/logs and Git/build/dependency directories. Filled env files belong **outside** the repository regardless of ignore patterns.
- Both entrypoints fail closed if production validation fails. Shell sequencing regression tests use stubs solely to prove no server starts after guard failure; stubs are not production integrations.

**Not container-certified here:** no Docker/Compose engine or registry access is available in this sandbox. YAML parsing, entrypoint tests, native builds and local application tests do not replace an actual image build, runtime/read-only/CA/network/health test. Image digests and Python dependencies are not yet production-pinned/scanned; an approved immutable artifact/lock is a release gate. Never present these templates as an already working stack.

## Operator setup (no secrets in commands/history)

1. Approve hosting, isolated test PostgreSQL and Redis, non-production Supabase project, staging domain/TLS and monitoring destination. No real customers/technicians or payments.
2. Copy `deploy/staging/*.env.example` to an approved private directory outside the checkout. Restrict filled files to the deployment owner, mode 0600. Use secret-manager injection where supported. Empty values are intentional blockers, not defaults to fill with fake keys.
3. Populate backend, frontend and a **separate migration-role copy** of the backend template according to `PRODUCTION_ENVIRONMENT_SETUP.md`. API role must not have DDL permission. Set exactly the same frontend origin/Supabase project and compatible exact host lists. Inject a strong authorized rediss URL and verified CA trust.
4. Populate the operator interpolation file with absolute private-file/CA paths, exact build authorities and a reviewed artifact tag identifying the actual working-tree artifact, not merely the base commit. Do not carry DDL credentials in the backend web env. Database URLs require verify-full + sslrootcert=/run/secrets/db-ca.pem; CA file is mounted read-only.
5. Close the provider, ingress, monitoring and data-safety acceptance checks below. Media/scanner/maps/external notifications/payments stay disabled unless their own approval gates are separately met. Template defaults intentionally exclude them.

## Reproducible commands for an authorized release job

Run from repository root; shell variables below contain **paths only**, not credential values. The following are future operator instructions, **not commands executed against hosted services in Phase21**:

```sh
# Set OPERATOR_ENV_FILE privately to the approved interpolation-file path.
# A Compose v2 installation and an approved container registry/engine are prerequisites.
docker compose --env-file "$OPERATOR_ENV_FILE" -f deploy/staging/compose.yaml config --quiet
docker compose --env-file "$OPERATOR_ENV_FILE" -f deploy/staging/compose.yaml build backend frontend
# Container entrypoints run the redacted production shape gates before these commands.
docker compose --env-file "$OPERATOR_ENV_FILE" -f deploy/staging/compose.yaml run --rm --no-deps migrate python -m alembic current
docker compose --env-file "$OPERATOR_ENV_FILE" -f deploy/staging/compose.yaml run --rm --no-deps migrate python -m alembic history
# STOP here until backup/restore checkpoint, target revision/drift and approval are recorded.
docker compose --env-file "$OPERATOR_ENV_FILE" -f deploy/staging/compose.yaml run --rm --no-deps migrate
# Verify revision 0018 and constraints before opening app traffic.
docker compose --env-file "$OPERATOR_ENV_FILE" -f deploy/staging/compose.yaml up -d backend frontend
```

Do not run resolved `compose config`, shell tracing or environment inspection into logs. Validate with --quiet. No arbitrary public port publishing. The API readiness healthcheck must become healthy, then an authorized operator checks actual HTTPS ingress; a local container healthcheck does not prove external TLS/Auth/backup readiness. Inspect the guarded fixed-code failure, not credential values, on startup failure. Do not bypass the guard with development mode.

Native commands used by artifacts, if an approved host uses a process supervisor instead:

```sh
# backend/, real approved variables injected via secret manager
python -m pip install -r requirements.txt
python -m app.core.production
python -m alembic current
# Single controlled migration job only after checkpoint/approval:
python -m alembic upgrade head
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-proxy-headers --no-access-log

# frontend/, exact approved nonsensitive build hosts supplied at build time
npm ci
npm run typecheck
npm run lint
npm run test:api
npm run build
# Full runtime environment present; code/shape checks alone do not verify providers.
npm run validate:production
npm run start -- --port 3000
```

Do not migrate inside every API worker. Migration connections have a separate qualified-owner lock/statement/time budget; runtime pool timeouts do not constrain Alembic DDL. Record approved server/client versions and CA/role compatibility. 0007/0018 compatibility policy is in `MIGRATION_COMPATIBILITY.md`; Phase21 does not change historical revisions.

## Hosted acceptance: record each outcome, never infer from unit tests

- Container images actually build; nonroot/read-only/tmpfs and mounted CA work; runtime does not download dependencies; exact artifact/dependency scan retained. Missing/invalid config must stop both services without printing secrets.
- Real DNS/HTTPS valid chain/hostname, no insecure overrides, trusted origin/Host and rejected forged forwarded headers; API cannot be bypassed from unapproved networks. Cookie flags/CSRF validated in a real HTTPS browser. CORS only exact frontend origin; no credentialed wildcard.
- Fresh and previous-version upgrade on approved disposable hosted DB, current/history 0018, preserved data/indexes/FKs; real runtime + separate migration role privileges; representative contention/pools and restore on new target.
- Production Redis startup ping, multi-instance rate counters, 429/Retry-After, outage 503 and recovery; edge auth limits; PG lease-expiry/duplicate/retry checks retained. No simulation worker on real jobs.
- Real Supabase signup/code/login/session/refresh/logout/recovery + customer/technician provisioning and admin/suspended isolation, following the exact Auth checklist in environment setup. No callback/PKCE claim.
- `/health` liveness and `/api/v1/ready` no-store/coarse DB-head+limiter behavior. Safe generated request IDs visible in logs and browser response; no raw request bodies, queries, codes, tokens, addresses, GPS or media in logs/error sink.
- Actual monitoring sink/probes/alert recipient and synthetic outage exercise. Readiness is not a customer journey probe. Media stays disabled; users cannot upload real documents into a pretend scanner.
- Complete the customer/technician/admin synthetic-account journey and negative ownership checks from `MVP_RELEASE_CHECKLIST.md`. Keep records/request IDs without passwords or private screenshots.

## Rollback and incident procedure

Before migration: known target/current revision, qualified-owner approval, verified backup/PITR restore checkpoint, application/schema compatibility and writer pause/expand-contract plan. On unexpected schema/default/type drift or DDL failure, stop and inspect; never stamp head, drop application tables, blindly rerun/destructively downgrade or cast audit flags to conceal failure.

If release fails: stop intake and affected workers; retain restricted logs/audit/request IDs; choose compatible previous app artifact only after schema compatibility review. 0018→0017 keeps the valid false default; older downgrades can destroy history and are not a production rollback plan. Prefer reviewed forward repair or restore to a **new isolated target**, validate all preserved data/ownership and migration state, reconcile writes after checkpoint, and obtain explicit approval before repointing services/reopening. Preserve failed target for qualified investigation. No automatic financial execution or real onboarding during recovery.
