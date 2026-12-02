# Production deployment and rollback runbook

**Release gate: NOT READY FOR PUBLIC LAUNCH. This is a preparation runbook, not deployment authorization.** Phase20 supersedes the local migration blocker: see `RELEASE_BLOCKER_REGISTER.md`, `MIGRATION_COMPATIBILITY.md`, `POSTGRESQL_VERIFICATION.md`, `PRODUCTION_CONFIGURATION_VALIDATION.md` and `../PHASE20_FINAL_REPORT.md`. No hosting, DNS, TLS, managed database, Redis, cloud storage, monitoring or backup account has been configured or verified. Phase19 remains a historical report.

## Architecture and release prerequisites

Retain the modular monolith: browser → HTTPS Next.js App Router/BFF → private HTTPS FastAPI API → PostgreSQL. Redis supplies shared abuse counters. Browsers call relative `/api/auth/*` and `/api/backend/v1/*`, never a browser-side localhost backend URL. Session credentials stay in server-managed cookies; no service-role key belongs in the browser.

Before a release owner may authorize even supervised real users:

- Review the documented Phase20 published-history compatibility exception: only 0007's Boolean default is corrected, with forward normalization in 0018. Fresh and incremental local PostgreSQL migration tests now pass. Neither stamping head nor `metadata.create_all()` is an acceptable deployment workaround. Review installation drift and qualified-owner approval before applying this artifact anywhere hosted.
- Rehearse fresh and current-version upgrades, representative data/constraints, rollback/restore, capacity and failover on the approved hosted PostgreSQL service. Phase20 independent-session tests include **fully migrated schemas**; this is local bounded evidence, not hosted database certification.
- Approve Supabase project, JWT issuer/JWKS/audience, email-code templates and end-to-end auth, mail delivery and account provisioning on real HTTPS staging. No callback/PKCE route is implemented.
- Implement/test an approved private storage adapter and real scanner, **or explicitly exclude all media/document onboarding from a reviewed pilot scope**. Current runtime production configuration permits only disabled storage/scanner. Keys alone cannot turn the S3/Cloudinary protocols into adapters.
- Designate deployment, security, database/restore, support and qualified adult/business/legal owners. Complete pilot and security checklists. Phases13–17 remain PARTIALLY COMPLETE.

## Build/start contract (commands for a future approved environment)

Node >=22.13.0 is declared in `frontend/package.json`; use the lockfile and a supported Python runtime with `backend/requirements.txt`. Backend versions currently use ranges, not a reproducible production hash lock: produce a reviewed, vulnerability-scanned release artifact/lock before hosting.

Existing deployment preparation is present, but has not been deployed or provider-certified:

- Phase21 `../deploy/staging/` contains backend/frontend Dockerfiles, Compose with a separate release-profile migration service, fail-closed production entrypoints, blank environment templates and monitoring examples. See [the staging guide](STAGING_DEPLOYMENT_GUIDE.md). Actual Docker image build/runtime acceptance remains **NOT RUN**; no Docker engine was available.
- Phase23 `../deploy/render/render.yaml` prepares two free native Render web services on `arena/ba4a3330-fixnear`, reusing the same production entrypoints and dynamic `$PORT`. The selected proposal remains Render Next.js/FastAPI + direct Neon PostgreSQL + Supabase Auth + native TLS Redis; it does not replace the modular monolith or provision those data services. See [the Phase23 owner handoff](../PHASE23_FINAL_REPORT.md).
- The Render Blueprint is unapplied. Automatic deployment is off, but initial Blueprint creation can still create/deploy services. Publication, resource creation and deployment each require explicit authorization; do not apply it or deploy the old base snapshot as a shortcut.
- Templates and static checks do not prove hosting, HTTPS/proxy/CSRF behavior, provider connectivity, monitoring, hosted recovery or a reproducible/scanned artifact. Keep production uploads/scanning and external notification delivery disabled; Phase13 financial execution remains parked.

```sh
# Frontend artifact; inject real approved environment via secret manager, not shell history.
cd frontend
npm ci
npm run typecheck
npm run lint
npm run test:api
# Mandatory offline shape gate in the approved environment; does not verify providers.
npm run validate:production
npm run build
# Keep the process supervised; bind to the platform-provided port on all interfaces.
npm run start -- --port "$PORT"
```

```sh
# Backend artifact/start from backend/, after separate approved migration job.
python -m pip install -r requirements.txt
python -m app.core.production
python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" \
  --no-proxy-headers --no-access-log
# Future approved one-off migration job only AFTER target/history/drift review,
# an approved backup/recovery checkpoint and explicit migration authorization:
# python -m alembic current
# python -m alembic upgrade head
```

Do not execute migrations in every web worker or serve requests while an incompatible migration runs. Use a single release job, backup/checkpoint and maintenance or expand/contract strategy. Do not run Phase13 payment/ledger/webhook simulations or notification delivery simulations against real records. No automated financial execution is enabled or authorized here.

## Environment contract

Do not copy sample domains or create dummy secrets to make validation pass. Supply actual approved values privately.

| Setting                                                                              | Required meaning                                                                                                                                                                                                                                      |
| ------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `APP_ENV=production`                                                                 | Required for both hosted staging and production; `development`/`test` are local only. Production guard runs before app initialization.                                                                                                                |
| `NODE_ENV=production`                                                                | Set by production Next.js runtime; enables Secure `__Host-` cookies, HSTS and strict host requirement.                                                                                                                                                |
| `FRONTEND_URL`                                                                       | Exact HTTPS browser origin, no path/query/userinfo. Same trusted origin in both services.                                                                                                                                                             |
| `BACKEND_URL`                                                                        | Exact HTTPS API origin. API should be private ingress even though URLs have HTTPS.                                                                                                                                                                    |
| `FIXNEAR_API_BASE_URL`                                                               | Next.js server-only HTTPS API origin, no `/api/v1` suffix. Never `NEXT_PUBLIC_`.                                                                                                                                                                      |
| `FIXNEAR_ALLOWED_HOSTS`                                                              | Next exact comma-separated authorities; nondefault ports explicit, no wildcards. Required during build and startup.                                                                                                                                   |
| `BACKEND_ALLOWED_HOSTS`                                                              | Backend JSON list of exact DNS hostnames without schemes/ports/wildcards. Starlette matches the hostname; configure ingress separately for permitted ports. Health probe Host must match.                                                             |
| `FIXNEAR_TRUST_PROXY_HEADERS=false`                                                  | Default. Only turn on with private ingress that overwrites forwarded host/proto and prevents direct access. Never trust appended client values.                                                                                                       |
| `CORS_ORIGINS`                                                                       | Exact JSON HTTPS origin list, typically the single frontend; never `*`. Cross-origin credentials remain disabled.                                                                                                                                     |
| `DATABASE_URL`                                                                       | Server-only `postgresql+psycopg` runtime URL, least-privilege application role; use approved TLS/certificate requirements such as `sslmode=verify-full`. Production guard checks URL shape, **not TLS or connectivity**.                              |
| `ALEMBIC_DATABASE_URL`                                                               | Separate secret for a narrowly controlled migration role. It must never reach Next.js or ordinary web workers.                                                                                                                                        |
| `DATABASE_POOL_SIZE=5`, `DATABASE_MAX_OVERFLOW=5`, `DATABASE_POOL_TIMEOUT_SECONDS=5` | Defaults **per process**; budget total workers × (size + overflow), plus jobs/admin reserve, below DB max connections. Runtime PostgreSQL also sets UTC, 5s connect/lock timeout, 15s statement timeout. Verify compatibility with the chosen pooler. |
| `SUPABASE_URL`, `SUPABASE_JWKS_URL`, `SUPABASE_JWT_ISSUER`, `SUPABASE_JWT_AUDIENCE`  | Approved project values; HTTPS URL shape is validated. Backend requires explicit JWKS and issuer, not automatic inference from `SUPABASE_URL`. Signature verification allows ES256/RS256, not legacy shared-secret signing.                           |
| `SUPABASE_ANON_KEY`                                                                  | Next.js server-only public-project API key; never substitute a service-role key. Provider-side confirmation/templates must be configured.                                                                                                             |
| `RATE_LIMIT_ENABLED=true`, `RATE_LIMIT_REDIS_URL`                                    | Production requires Redis and successful startup ping. TLS/private-network/ACL policy must be configured on real Redis. A later outage fails limited requests closed.                                                                                 |
| `RATE_LIMIT_TRUSTED_PROXIES`                                                         | JSON of only actual private ingress IPs/CIDRs; never all-address CIDRs. Keep Uvicorn proxy parsing disabled so the app sees the real peer.                                                                                                            |
| `STORAGE_PROVIDER=disabled`, `STORAGE_SCANNER_MODE=disabled`                         | Only permitted production state until reviewed adapters/scanning exist. Do not set local/deterministic mode to bypass this gate.                                                                                                                      |
| `MOCK_WEBHOOK_TEST_SECRET`                                                           | Unset in production. Phase13 stays parked; no real payment credentials.                                                                                                                                                                               |
| `NEXT_PUBLIC_MAPTILER_KEY`                                                           | Optional **restricted public tile key**, never a server secret. Domain restrictions, billing/privacy/attribution and authorized tile test required. Empty uses the schematic/manual fallback.                                                         |

The Supabase auth BFF gate calls the backend without forwarding visitor IPs. Backend network limiting alone therefore collapses multiple visitors behind the BFF. Configure a trusted edge per-client auth/abuse limit, body-size/time limits and bot controls; do not blindly forward a browser-provided IP to solve this.

## Health, monitoring and privacy

- `/health` and `/api/v1/health`: stable process liveness only; do not interpret `ok` as a working database/auth service.
- `/api/v1/ready`: DB connection + expected Alembic revision + limiter operation; returns only `ready`/`not_ready`, 503 on dependency/schema failure, `Cache-Control: no-store`. It is rate-limited and not a complete auth/storage/provider/backup/legal check. Current migration head means `0019_auth_sessions_language` (including durable application logout revocations and technician language preference); update probe expectations with future reviewed migrations. Do not purge session revocations while the corresponding provider session can still refresh.
- Generated `X-Request-ID` is a 32-character hex value, never accepted from the client. Safe access JSON contains method, matched route template (not raw path/IDs), status and duration. Generic unexpected errors carry the same correlation ID. BFF forwards only fixed-shape correlation IDs and bounded numeric Retry-After headers. BFF-local rejection/network errors may have no API ID.
- Default raw Uvicorn access/httpx/httpcore URL logging is suppressed. Do not re-enable provider request logs, SQL echo, cookie/body dumps, session replay or unsanitized exception capture. Reverse proxies/CDNs must also suppress query/body/cookie/address/token/OTP logging; app sanitization does not configure them.
- Monitoring integration point is the JSON log stream plus private synthetic checks. No telemetry backend, alert delivery or paging has been connected. Configure alert owners and verify actual alerts for readiness failures, 5xx, Redis outages, auth errors, DB pool/lock saturation, old queue jobs/retries/dead letters, purge failures and elevated access denials. Set thresholds from staging load, not invented production baselines.
- Logs/audits have different access/retention needs. Grant restricted security/support access, redact support exports, and approve retention before collection. Do not use raw user IDs as public metric labels.

## Staging smoke and rollback gate

With release approval and authorized test accounts only: verify HTTPS redirects/certificates, exact hosts/rejected forged forwarded headers, signup/email code/confirmation/login/session refresh/expiry/recovery/logout, current-user provisioning, role denial, complete customer→vetted technician assignment→inspection→customer quote decision→completion→warranty/support flow, paused/stopped/stale location and unauthorized reads, notification isolation and media-disabled states. Test 320px through desktop, keyboard and reduced motion. Use synthetic clearly marked staging records only; no real sends except explicitly authorized provider tests.

Before changing ingress: record immutable artifact/version, schema revision, secret version identifiers (not values), backup checkpoint, restore target, feature exclusions, named approver and rollback decision time. Keep old compatible artifact available. On auth/privacy/data-integrity issues stop intake immediately. Roll back application only if schema-compatible; for destructive/incompatible schema changes enter maintenance and use the approved restore/forward-fix plan. Never casually downgrade or restore over new customer records. See `DATABASE_BACKUP_AND_RECOVERY.md`.
