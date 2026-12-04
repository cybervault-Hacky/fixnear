# Phase 11 verification commands — 2026-12-02

All commands were executed locally on `arena/d7c2af62-fixnear`, HEAD `c851a028e9494d48c60a2db042f7a7f58f5e484f`. Working directory is repository root unless noted. No environment files or live credentials were created. Paths containing `tokens` hold ephemeral offline signed test identities outside Git; their contents are intentionally excluded.

## Inspection and preservation

Inspected `git branch --show-current`, `git rev-parse HEAD`, `git status --short`, the Phase 10 report and relevant booking/event/notification/outbox/auth/BFF/UI/test code before editing. Saved initial binary diff/status and a complete docs copy to `/tmp/fixnear-phase11/`. At closure compared and restored all 305 original docs/evidence files byte-for-byte; regenerated evidence is separately under `regenerated-legacy/`. `preserved-documents.json` contains the original hashes.

## Backend, migrations and dependencies

```sh
FIXNEAR_TEST_POSTGRES_URL='postgresql+psycopg://postgres@/fixnear_test_phase11?host=/tmp/fixnear-pg-phase10' \
FIXNEAR_TEST_PG_BIN=/home/user/fixnear/.venv/lib/python3.11/site-packages/pgserver/pginstall/bin \
.venv/bin/pytest backend/tests -q
.venv/bin/ruff check backend
.venv/bin/python -m compileall -q backend/app backend/migrations backend/tests
.venv/bin/python -m pip check
git diff --check
```

Final full backend: **513 passed**, no skips, one existing Starlette/httpx deprecation warning. This includes migrated PostgreSQL concurrency, upgrade/downgrade/preservation, schema consistency and backup/restore tests, plus 10 new Phase 11 tests. Focused tests also ran throughout development:

```sh
.venv/bin/pytest backend/tests/test_phase11_notifications.py -q
FIXNEAR_TEST_POSTGRES_URL='postgresql+psycopg://postgres@/fixnear_test_phase11?host=/tmp/fixnear-pg-phase10' \
.venv/bin/pytest backend/tests/test_phase11_postgresql.py -q
.venv/bin/pytest backend/tests/test_notifications.py backend/tests/test_notification_delivery.py -q
```

For each browser profile a dedicated database was created using `pgserver.get_server('/tmp/fixnear-pg-phase10').psql('CREATE DATABASE <name>')`, then:

```sh
cd backend
ALEMBIC_DATABASE_URL='postgresql+psycopg://postgres@/<name>?host=/tmp/fixnear-pg-phase10' ../.venv/bin/alembic upgrade head
```

Final profiles: `fixnear_test_phase11_legacy45final`, `fixnear_test_phase11_legacy27`, `fixnear_test_phase11_acceptance`, `fixnear_test_phase11_final10`, `fixnear_test_phase11_generic`. Fresh migration logs remain in `/tmp/fixnear-phase11/logs/db-*.txt`. All upgrade through existing head `0022_booking_lifecycle`; Phase 11 adds no schema migration.

Real in-app worker execution against the disposable acceptance DB:

```sh
PYTHONPATH=backend \
DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase11_acceptance?host=/tmp/fixnear-pg-phase10' \
.venv/bin/python -m app.workers.in_app_notifications
```

Result: verified 100 persisted in-app inbox records. This does not mean user receipt/read and did not invoke an external adapter.

## Frontend gates — frontend/

```sh
npm run typecheck
npm run lint
npm run test:api
FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000,localhost:3443 npm run build
npm audit
npm audit --omit=dev
```

101 API tests pass, including two new SSE BFF tests. Both audits report zero vulnerabilities. Production build passes with host validation enabled.

## Real-local browser environment

Reused the guarded `tests.support.phase8_server` with real PostgreSQL/application endpoints, signed offline identities and the actual JWT verifier. This bridge does not verify a live Supabase service. API process profile (substitute the database and token filename listed above):

```sh
APP_ENV=test LOG_LEVEL=WARNING FIXNEAR_PHASE6_ISOLATED=1 \
FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase11/tokens-acceptance.json \
DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase11_acceptance?host=/tmp/fixnear-pg-phase10' \
FRONTEND_URL=https://localhost:3443 PYTHONPATH=backend \
.venv/bin/uvicorn tests.support.phase8_server:app --host 0.0.0.0 --port 8765 --log-level warning
```

Acceptance/private-media profile additionally used `STORAGE_PROVIDER=local`, `STORAGE_LOCAL_DIRECTORY=/tmp/fixnear-phase11/objects-acceptance`, `STORAGE_SCANNER_MODE=deterministic` and a generated local `STORAGE_DOWNLOAD_SECRET` (not recorded). Lifecycle and generic profiles had their own freshly seeded DBs. No production records were touched.

The temporary TLS proxy `/tmp/fixnear-phase11/tls_proxy.py` forwards HTTPS :3443 → Next :3456, HTTPS :8443 → API :8765 and, for legacy dashboard tests, HTTPS :3000 → Next :3456. Its SSE branch flushes `read1` chunks rather than buffering the response. `/tmp/fixnear-phase11/tls_proxy_no3000.py` omits :3000 for the generic development profile. Chromium NSS and Node trust the existing disposable CA. Certificate verification stayed enabled everywhere.

Next production process, from frontend/:

```sh
FIXNEAR_ALLOWED_HOSTS=localhost:3443,127.0.0.1:3000,localhost:3000,3456-i3gzchthyjgmhxdujzug1.e2b.app \
FIXNEAR_TRUST_PROXY_HEADERS=true FRONTEND_URL=https://localhost:3443 \
FIXNEAR_API_BASE_URL=https://localhost:8443 SUPABASE_URL=https://localhost:8443 \
SUPABASE_ANON_KEY=offline-local-harness \
NODE_EXTRA_CA_CERTS=/tmp/fixnear-phase10-final/tls/cert.pem npm run start -- --port 3456
```

Provider-unconfigured auth profile omitted `SUPABASE_URL` and `SUPABASE_ANON_KEY`, retaining `FRONTEND_URL` and the API. These settings never reference a live provider.

Legacy config `/tmp/fixnear-phase10-closure/legacy.config.cjs` (unchanged from Phase 10) selects one Chromium worker, `https://127.0.0.1:3000`, `ignoreHTTPSErrors:false`, `/tmp/chromium`, `--no-sandbox`, retained failure traces and JSON output at `CLOSURE_JSON`. Specs explicitly targeting `https://localhost:3443` retain that origin.

The following common variables apply to real-local commands below:

```sh
export NODE_EXTRA_CA_CERTS=/tmp/fixnear-phase10-final/tls/cert.pem
export LD_LIBRARY_PATH=/tmp/fixnear-phase10-final/browser-libs/lib
```

### Dashboard and technician — 35 passed

```sh
FIXNEAR_E2E_REAL_DASHBOARD=1 FIXNEAR_E2E_REAL_TECHNICIAN=1 \
FIXNEAR_PHASE4_TOKEN_FILE=/tmp/fixnear-phase11/tokens-legacy45final.json \
FIXNEAR_PHASE5_TOKEN_FILE=/tmp/fixnear-phase11/tokens-legacy45final.json \
CLOSURE_JSON=/tmp/fixnear-phase11/legacy45final.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase4-dashboard phase5-technician --output=/tmp/fixnear-phase11/legacy45final-results
```

### Catalog and management — 12 passed

```sh
FIXNEAR_E2E_REAL_CATALOG=1 FIXNEAR_E2E_PHASE7=1 \
FIXNEAR_PHASE7_TOKEN_FILE=/tmp/fixnear-phase11/tokens-legacy27.json \
CLOSURE_JSON=/tmp/fixnear-phase11/legacy27.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase2-homepage phase7-management --grep 'actual local BFF|@phase7' --output=/tmp/fixnear-phase11/legacy27-results
```

### Matching and HomePassport — 10 passed, default test budget

```sh
FIXNEAR_E2E_PHASE8=1 FIXNEAR_E2E_PHASE9=1 \
FIXNEAR_PHASE8_TOKEN_FILE=/tmp/fixnear-phase11/tokens-acceptance.json \
FIXNEAR_PHASE9_TOKEN_FILE=/tmp/fixnear-phase11/tokens-acceptance.json \
FIXNEAR_PHASE8_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase11_acceptance?host=/tmp/fixnear-pg-phase10' \
CLOSURE_JSON=/tmp/fixnear-phase11/legacy89-acceptance.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase8-real-matching phase9-homepassport --output=/tmp/fixnear-phase11/legacy89-acceptance-results
```

### Private media — 4 passed

```sh
FIXNEAR_E2E_PHASE9_CLOSURE=1 \
FIXNEAR_PHASE9_TOKEN_FILE=/tmp/fixnear-phase11/tokens-acceptance.json \
FIXNEAR_PHASE9_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase11_acceptance?host=/tmp/fixnear-pg-phase10' \
FIXNEAR_PHASE9_OBJECT_DIRECTORY=/tmp/fixnear-phase11/objects-acceptance \
CLOSURE_JSON=/tmp/fixnear-phase11/legacy9closure.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase9-acceptance --output=/tmp/fixnear-phase11/legacy9closure-results
```

### Provider-unconfigured auth — 3 passed

```sh
FIXNEAR_E2E_REAL_AUTH=1 FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase11/tokens-acceptance.json \
CLOSURE_JSON=/tmp/fixnear-phase11/legacy6.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase6-auth --grep 'unconfigured provider|real TLS' --output=/tmp/fixnear-phase11/legacy6-results
```

### Phase 10 final-source lifecycle regression — 4 passed

```sh
FIXNEAR_E2E_PHASE10=1 FIXNEAR_PHASE10_TOKEN_FILE=/tmp/fixnear-phase11/tokens-final10.json \
FIXNEAR_PHASE10_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase11_final10?host=/tmp/fixnear-pg-phase10' \
CLOSURE_JSON=/tmp/fixnear-phase11/real10-final-source.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase10-lifecycle --output=/tmp/fixnear-phase11/real10-final-source-results
```

### Phase 11 real-local acceptance — 5 passed

```sh
FIXNEAR_E2E_PHASE11=1 FIXNEAR_PHASE11_TOKEN_FILE=/tmp/fixnear-phase11/tokens-acceptance.json \
CLOSURE_JSON=/tmp/fixnear-phase11/real11-final.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase11-notifications --output=/tmp/fixnear-phase11/real11-final-results
```

### Final isolated general regression — 289 passed, 72 intentional guards

Stopped TLS :3000, used the no-3000 TLS proxy, and started the default dev server with `FIXNEAR_API_BASE_URL=http://127.0.0.1:8765 SUPABASE_URL=http://127.0.0.1:8765 SUPABASE_ANON_KEY=offline-local-harness npm run dev -- --port 3000`. The fresh generic API ran alone, not concurrently with the lifecycle workload (the shared public-read rate budget must remain enabled).

```sh
LD_LIBRARY_PATH=/tmp/fixnear-phase10-final/browser-libs/lib \
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium PLAYWRIGHT_CHROMIUM_ARGS=--no-sandbox \
PLAYWRIGHT_JSON_OUTPUT_FILE=/tmp/fixnear-phase11/regression-isolated-final.json \
npx playwright test --workers=2 --reporter=list,json --output=/tmp/fixnear-phase11/regression-isolated-final-results
```

All 72 skipped identities passed in the appropriate real-local profiles. `browser-coverage.json` asserts **361 unique passing cases**, no unexecuted cases, and records per-case passing runs. There is one overlap between the 35-case profile and general regression. Raw trace/JSON files containing ephemeral credentials are not copied into Git; durable text logs and the sanitized identity manifest are provided.
