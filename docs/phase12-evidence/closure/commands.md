# Phase 12 closure commands — 2026-12-02

Repository root: `/home/user/fixnear`; branch `arena/d7c2af62-fixnear`. No environment files, commits, pushes or deployments. All providers below are guarded disposable local test infrastructure, not live accounts or credentials.

## Backend, schema, migrations and dependencies

```sh
FIXNEAR_TEST_POSTGRES_URL='postgresql+psycopg://postgres@/fixnear_test_phase12?host=/tmp/fixnear-pg-phase10' \
FIXNEAR_TEST_PG_BIN=/home/user/fixnear/.venv/lib/python3.11/site-packages/pgserver/pginstall/bin \
.venv/bin/pytest backend/tests -q
.venv/bin/ruff check backend
.venv/bin/python -m compileall -q backend/app backend/migrations backend/tests
.venv/bin/python -m pip check
git diff --check
```

The final-source run is `backend-final-source.txt`. The full suite includes PostgreSQL concurrency, all migration upgrade/downgrade/preservation/schema consistency and backup/restore tests. Disposable databases were created/migrated with:

```sh
bash /tmp/fixnear-phase10-closure/new-db.sh fixnear_test_phase12_all
```

The same command was executed with the suffixes `browser`, `final`, `generic`, `notifications`, `legacy45`, `legacy27`, `matching`, `media`, `auth`, `lifecycle`. All names have the `fixnear_test_phase12_` prefix. The existing `fixnear_test_phase12` database was used only by backend tests, which isolate schemas.

## Frontend gates (frontend/)

```sh
npm run test:api
npm run typecheck
npm run lint
FIXNEAR_ALLOWED_HOSTS=localhost:3443,127.0.0.1:3000,localhost:3000 npm run build
npm audit
npm audit --omit=dev
npx prettier --check e2e/phase12-technician-jobs.spec.ts e2e/phase8-bookings.spec.ts \
  features/bookings/components/TechnicianJobReports.tsx \
  features/bookings/components/TechnicianJobRequests.tsx \
  features/bookings/components/TechnicianBookingDetailPage.tsx \
  app/admin/technician-job-management/page.tsx
npx playwright test --list --reporter=json
```

## Real-local API profiles

All use the existing explicitly guarded `tests.support.phase8_server`; real routes, JWT verification, SQLAlchemy and migrated PostgreSQL are exercised. Only offline identities/eligibility are seeded. Application bookings/offers/reports/decisions are created through the actual browser/BFF/API, not inserted as production samples. The expiry case uses `tests.support.phase12_expire_offer` to advance only invitation deadlines for its actual booking, with explicit disposable Unix-socket/database guards.

Executed API launch command (profile values below substitute `PROFILE`):

```sh
APP_ENV=test LOG_LEVEL=WARNING FIXNEAR_PHASE6_ISOLATED=1 \
FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-PROFILE.json \
DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase12_PROFILE?host=/tmp/fixnear-pg-phase10' \
FRONTEND_URL=https://localhost:3443 PYTHONPATH=backend \
STORAGE_PROVIDER=local STORAGE_LOCAL_DIRECTORY=/tmp/fixnear-phase12-close/objects-PROFILE \
STORAGE_SCANNER_MODE=deterministic \
STORAGE_DOWNLOAD_SECRET=local-disposable-phase12-acceptance-only-secret \
.venv/bin/uvicorn tests.support.phase8_server:app --host 0.0.0.0 --port 8765 --log-level warning
```

Profiles: `all` (six final Phase 12 cases), `notifications` (five live-notification cases), `matching` (matching/HomePassport), `media` (isolated household, private evidence and final lifecycle). `legacy45` and `legacy27` omitted all storage settings; the auth profile reuses the media API/identities after other work finishes. Each API process was stopped before starting the next. Earlier exploratory runs used `browser` and `final`; their results are not substituted for final acceptance.

Generic regression was isolated on API **8766**, database `fixnear_test_phase12_generic`, token file `tokens-generic.json`, `FRONTEND_URL=http://127.0.0.1:3000`, with storage settings omitted. This avoids shared rate-limit state with real-local acceptance.

Production Next process (frontend/):

```sh
FIXNEAR_ALLOWED_HOSTS=localhost:3443,127.0.0.1:3000,localhost:3000,3456-i3gzchthyjgmhxdujzug1.e2b.app \
FIXNEAR_TRUST_PROXY_HEADERS=true FRONTEND_URL=https://localhost:3443 \
FIXNEAR_API_BASE_URL=https://localhost:8443 SUPABASE_URL=https://localhost:8443 \
SUPABASE_ANON_KEY=offline-local-harness \
NODE_EXTRA_CA_CERTS=/tmp/fixnear-phase10-final/tls/cert.pem npm run start -- --port 3456
```

Strict local TLS proxies were started with `.venv/bin/python /tmp/fixnear-phase11/tls_proxy.py`, then the no-3000 variant while generic regression used port 3000. `/tmp/fixnear-phase12-close/tls3000.py` restores only the legacy HTTPS 3000 listener afterward. The original proxy code streams SSE chunks. Node and Chromium trust the disposable CA; real-local tests explicitly retain `ignoreHTTPSErrors:false`.

## Browser commands (frontend/)

All real-local commands share:

```sh
export NODE_EXTRA_CA_CERTS=/tmp/fixnear-phase10-final/tls/cert.pem
export LD_LIBRARY_PATH=/tmp/fixnear-phase10-final/browser-libs/lib
```

Six Phase 12 cases:

```sh
FIXNEAR_E2E_PHASE12=1 FIXNEAR_PHASE12_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-all.json \
FIXNEAR_PHASE12_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase12_all?host=/tmp/fixnear-pg-phase10' \
CLOSURE_JSON=/tmp/fixnear-phase12-close/phase12-all.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase12-technician-jobs \
  --output=/tmp/fixnear-phase12-close/all-results
```

General regression (separate generic API; first start this dev server in frontend/):

```sh
FIXNEAR_API_BASE_URL=http://127.0.0.1:8766 SUPABASE_URL=http://127.0.0.1:8766 \
SUPABASE_ANON_KEY=offline-local-harness npm run dev -- --port 3000
LD_LIBRARY_PATH=/tmp/fixnear-phase10-final/browser-libs/lib \
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium PLAYWRIGHT_CHROMIUM_ARGS=--no-sandbox \
PLAYWRIGHT_JSON_OUTPUT_FILE=/tmp/fixnear-phase12-close/generic-final.json \
npx playwright test --workers=2 --reporter=list,json --output=/tmp/fixnear-phase12-close/generic-final-results
```

Dashboard/technician:

```sh
FIXNEAR_E2E_REAL_DASHBOARD=1 FIXNEAR_E2E_REAL_TECHNICIAN=1 \
FIXNEAR_PHASE4_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-legacy45.json \
FIXNEAR_PHASE5_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-legacy45.json \
CLOSURE_JSON=/tmp/fixnear-phase12-close/legacy45.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase4-dashboard phase5-technician \
  --output=/tmp/fixnear-phase12-close/legacy45-results
```

Catalog/management:

```sh
FIXNEAR_E2E_REAL_CATALOG=1 FIXNEAR_E2E_PHASE7=1 \
FIXNEAR_PHASE7_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-legacy27.json \
CLOSURE_JSON=/tmp/fixnear-phase12-close/legacy27.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase2-homepage phase7-management \
  --grep 'actual local BFF|@phase7' --output=/tmp/fixnear-phase12-close/legacy27-results
```

Matching/concurrent acceptance and HomePassport (one initial household case failed after the matching workload; all four household cases subsequently passed isolated):

```sh
FIXNEAR_E2E_PHASE8=1 FIXNEAR_E2E_PHASE9=1 \
FIXNEAR_PHASE8_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-matching.json \
FIXNEAR_PHASE9_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-matching.json \
FIXNEAR_PHASE8_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase12_matching?host=/tmp/fixnear-pg-phase10' \
CLOSURE_JSON=/tmp/fixnear-phase12-close/matching.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase8-real-matching phase9-homepassport \
  --output=/tmp/fixnear-phase12-close/matching-results
```

Isolated household and private-media suites (same exported environment, separate invocations with a rate-window pause):

```sh
export FIXNEAR_E2E_PHASE9=1 FIXNEAR_E2E_PHASE9_CLOSURE=1
export FIXNEAR_PHASE9_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-media.json
export FIXNEAR_PHASE9_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase12_media?host=/tmp/fixnear-pg-phase10'
export FIXNEAR_PHASE9_OBJECT_DIRECTORY=/tmp/fixnear-phase12-close/objects-media
CLOSURE_JSON=/tmp/fixnear-phase12-close/home.json npx playwright test \
  -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase9-homepassport --output=/tmp/fixnear-phase12-close/home-results
sleep 61
CLOSURE_JSON=/tmp/fixnear-phase12-close/media.json npx playwright test \
  -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase9-acceptance --output=/tmp/fixnear-phase12-close/media-results
```

Final lifecycle:

```sh
FIXNEAR_E2E_PHASE10=1 FIXNEAR_PHASE10_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-media.json \
FIXNEAR_PHASE10_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase12_media?host=/tmp/fixnear-pg-phase10' \
CLOSURE_JSON=/tmp/fixnear-phase12-close/lifecycle.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase10-lifecycle \
  --output=/tmp/fixnear-phase12-close/lifecycle-results
```

Live notifications:

```sh
FIXNEAR_E2E_PHASE11=1 FIXNEAR_PHASE11_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-notifications.json \
CLOSURE_JSON=/tmp/fixnear-phase12-close/live.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase11-notifications \
  --output=/tmp/fixnear-phase12-close/live-results
```

Provider-unconfigured auth uses the production Next launch above **without** `SUPABASE_URL` and `SUPABASE_ANON_KEY`, then:

```sh
FIXNEAR_E2E_REAL_AUTH=1 FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase12-close/tokens-media.json \
CLOSURE_JSON=/tmp/fixnear-phase12-close/auth.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase6-auth \
  --grep 'unconfigured provider|real TLS' --output=/tmp/fixnear-phase12-close/auth-results
```

## Independent persistence and coverage (repository root)

```sh
PYTHONPATH=backend \
FIXNEAR_PHASE12_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase12_all?host=/tmp/fixnear-pg-phase10' \
.venv/bin/python docs/phase12-evidence/closure/verify_database.py
.venv/bin/python docs/phase12-evidence/closure/verify_coverage.py
```

Coverage uses only case identities and statuses from local raw JSON; no JWTs/cookies/traces are published. The authoritative case inventory is the current `playwright test --list` output, including the new expiry case added after generic discovery. Rate-window sleeps preserve normal production limits rather than raising them. Intermediate failures and their resolution are documented in the final verification report.
