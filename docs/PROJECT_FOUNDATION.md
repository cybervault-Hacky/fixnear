# Project foundation and local development

This guide describes the existing architecture, not a replacement application or
production certification. Phase 1 work does not authorize deployment or financial
execution. Historical phase-report numbers are not the approved roadmap baseline.

## Architecture and ownership

- `frontend/app/`: Next.js App Router pages and server-only route handlers. React,
  strict TypeScript (`tsconfig.json`), Tailwind v4 (`app/globals.css`), npm with
  `package-lock.json`; Node 22 (minimum 22.13).
- `frontend/features/`: domain UI; `components/`: reusable controls/layout;
  `lib/api/`: shared API client and typed domain adapters; `lib/server/auth.ts`:
  server-only session/provider handling. Browser requests use relative BFF URLs,
  never a browser-facing localhost backend address.
- `backend/app/api/v1/`: versioned FastAPI transport/dependencies;
  `schemas/`: Pydantic contracts; `services/`: business rules/transactions;
  `models/`: SQLAlchemy mappings; `auth/`: identity and database-backed roles;
  `core/`: settings, logging, guards and middleware; `db/`: lazy engine/session.
- `backend/migrations/`: the single Alembic history. Do not create another history
  or initialize a deployed database using `Base.metadata.create_all()`.
- `backend/tests/`, `frontend/tests/`, `frontend/e2e/`: backend, Node API/utility,
  and Playwright browser tests. Demo components are deliberately retained; their
  existence is not proof that an operational feature is connected.
- `deploy/`: existing preparation templates only; this guide does not apply them.

The empty/reserved `backend/app/repositories/` package is not a second data layer:
current services use injected SQLAlchemy sessions directly. Preserve this working
convention instead of duplicating models or API modules.

## Install and run

From the repository root, with Python 3.11 and Node 22 installed:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
cp .env.example .env
cp frontend/.env.example frontend/.env.local
cd frontend
npm ci --ignore-scripts --no-audit --no-fund
npm run dev
```

In another terminal, activate the same virtual environment and run:

```sh
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-proxy-headers --no-access-log
```

The development frontend defaults to port 3000. Set its trusted `FRONTEND_URL` to
its actual origin in `frontend/.env.local`. Backend CORS must use the same explicit
origin. The frontend BFF target is server-only `FIXNEAR_API_BASE_URL`; do not put
backend credentials in browser-public variables. See `frontend/.env.example` for
exact host/proxy controls. Set deployment-specific hosts explicitly for previews.

Liveness works without a database. Operational catalog/account/bookings require
a configured, migrated database, and protected actions require actual provider
identity and provisioned application roles. An unconfigured API should report an
error, not silently select demo data as production records.

## Environment contract

The backend reads the repository-root `.env` plus process environment through
`Settings`; Next reads its own `frontend/.env.local` plus process environment.
Blank optional secrets should be omitted rather than replaced with pretend keys.
Do not share real runtime env files with tests. Never print credentials or place
filled env files in Git. The examples remain the variable/default inventory.

| Group                                                                                   | Local use                                                           | Production requirement                                                                                         |
| --------------------------------------------------------------------------------------- | ------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `APP_ENV`, `APP_NAME`, `APP_VERSION`, `LOG_LEVEL`                                       | Development default; optional service name/version                  | `APP_ENV=production`, safe log level; names/versions are optional                                              |
| `FRONTEND_URL`, `BACKEND_URL`, `CORS_ORIGINS`, `BACKEND_ALLOWED_HOSTS`                  | Local origins; CORS is a JSON list                                  | Explicit matching HTTPS origins and exact backend hosts                                                        |
| `DATABASE_URL`, `ALEMBIC_DATABASE_URL`, `DATABASE_POOL_*`, `DATABASE_MAX_OVERFLOW`      | DB optional for liveness; migration URL may override runtime URL    | PostgreSQL psycopg, verify-full TLS, bounded pools, least-privileged runtime identity                          |
| `SUPABASE_*`                                                                            | Required only for corresponding real protected/auth flows           | Actual project, matching issuer/JWKS, audience and server-only public Auth key; never service-role in frontend |
| `RATE_LIMIT_*`                                                                          | Process-local memory by default                                     | Enabled, authenticated TLS Redis, verified trusted ingress; no silent memory fallback                          |
| `STORAGE_*`                                                                             | Disabled by default; local adapter/scanner is development/test only | Storage and scanner must remain disabled until separately supported                                            |
| `MOCK_WEBHOOK_TEST_SECRET`                                                              | Optional simulation testing only                                    | Forbidden; not a production payment integration                                                                |
| Frontend `FIXNEAR_*`                                                                    | BFF base URL, exact hosts, explicit proxy trust                     | HTTPS API URL, required exact host list, trusted-edge configuration                                            |
| `NEXT_PUBLIC_MAPTILER_KEY`                                                              | Optional, genuinely public/domain-restricted map key                | Optional provider acceptance; absence keeps fallback; never use a private key                                  |
| Test `FIXNEAR_TEST_POSTGRES_URL`, `FIXNEAR_TEST_PG_BIN`, `FIXNEAR_BACKUP_EVIDENCE_PATH` | Explicit isolated PostgreSQL/restore opt-in                         | Never set these to production resources                                                                        |

Production startup guards validate configuration shape, not successful provider
operation. See `PRODUCTION_CONFIGURATION_VALIDATION.md` and
`PRODUCTION_DEPLOYMENT.md` for full requirements. Do not bypass guards by labelling
production as development. No new provider credentials are needed for local tests.

## Database and migrations

Runtime engines are lazy, use pre-ping, and have bounded PostgreSQL pool/connect/
statement/lock timeouts. Importing the application does not create tables or open
a database connection. Request sessions always close; failures roll back. Services
explicitly own commit boundaries. The Alembic one-shot engine uses NullPool and
is disposed even if connecting/configuring/migrating fails.

For a **new, authorized, local development PostgreSQL database**, privately set
`DATABASE_URL` (or `ALEMBIC_DATABASE_URL` for DDL), then:

```sh
cd backend
python -m alembic heads
python -m alembic history
python -m alembic current
python -m alembic upgrade head
python -m alembic check
```

`upgrade` changes that explicitly configured database: it is never an import/startup
step. Do not run it on an unknown target. Existing databases require history/drift
inspection and approved backup/recovery first. Never stamp past a failure or reset,
drop or truncate a real database. See `MIGRATION_COMPATIBILITY.md` for the historical
0007 Boolean correction and forward 0018 normalization. Revision files are unchanged
by Phase 1. SQLite tests are useful but not PostgreSQL/Neon certification.

## API, health and logs

- `/health` and `/api/v1/health`: process liveness, no database access.
- `/api/v1/ready`: coarse database `SELECT 1`, installed Alembic head and limiter
  check; 200 ready or 503 not_ready, no-store. This is not an Auth/storage/backup/
  entire-marketplace readiness check. Do not use it as launch authorization.
- `/docs`, `/redoc`, `/openapi.json`: available in development/test; absent in
  production. Existing business endpoint URLs and response bodies are preserved.
- API schemas validate requests. Existing domain response/error contracts differ;
  do not normalize them with a breaking global envelope. Lists use existing bounded
  limit/offset conventions. BFF JSON/upload limits are path-specific; ingress must
  also enforce reviewed body/time limits for direct backend access.
- JSON logs allowlist request metadata, generate correlation IDs and omit raw URLs,
  request bodies and tokens. Readiness failures log a fixed warning plus exception
  type; unexpected errors return a generic response. Disable raw proxy/SDK request
  logging too. No hosted monitoring/alert receiver is established by this code.

## Tests and build

Use a clean checkout/environment with **no real root `.env` or frontend env files**.
Default tests use in-memory SQLite or pytest temporary files, overridden identity,
and local provider doubles. They do not require production credentials and must
not send customer messages. Do not run notification workers as a test substitute.

From repository root:

```sh
. .venv/bin/activate
python -m pip check
python -m compileall -q backend/app backend/migrations backend/tests
python -m ruff check --config backend/ruff.toml backend
cd backend
APP_ENV=test python -m pytest -q -p no:cacheprovider
python -m alembic heads
python -m alembic history
```

`heads`/`history` inspect scripts only. Pytest runs complete migration and metadata
drift checks on temporary SQLite databases, including destructive rollback only on
its own disposable fixtures. Optional PostgreSQL tests skip unless explicitly given
a guarded Unix-socket `/tmp/` target named `fixnear_test_*`; never relax those guards.
The restore drill additionally needs matching `pg_dump`/`pg_restore` tools. See
`POSTGRESQL_VERIFICATION.md` and `BACKUP_RESTORE_VERIFICATION.md` before opting in.

From `frontend/`:

```sh
npm run test:api
npm run lint
NEXT_TELEMETRY_DISABLED=1 FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000 npm run build
npm run typecheck
npm run test:e2e:list
# With an installed, approved Playwright Chromium browser:
npm run test:e2e
```

The production build generates route type declarations needed by standalone
`typecheck` in a fresh checkout. The build-only host list is not production provider
configuration. Browser tests start a local development server unless an existing
server is reused. Tests exercise provider fixtures, not real hosted integrations.
Playwright browser downloads require network access beyond npm.

`backend/ruff.toml` explicitly selects Ruff's E4/E7/E9/F correctness baseline so
checks do not inherit machine-local lint policy. Import sorting and wholesale
formatting are not acceptance gates; do not mass-format historical files. Ruff is
pinned in `requirements-dev.txt`; runtime Python dependencies retain existing ranges,
so a reviewed immutable production artifact remains later release work.

`.github/workflows/foundation.yml` runs local backend checks/SQLite tests and frontend
Node tests/lint/build/typecheck without secrets or deployment steps. It intentionally
does not claim PostgreSQL, browser, hosted Auth, infrastructure or production acceptance.
A successful local run is not evidence that GitHub Actions itself has executed.
