# Phase 10 closure commands (2026-12-02)

Working directory `/home/user/fixnear` unless a subsection says otherwise. No `.env` files were used. All identities/keys were ephemeral local test fixtures. Chromium was 158.0.8127.0 at `/tmp/chromium`; libraries came from the already-downloaded Chromium package's `al2023.tar.br`, extracted under `/tmp/fixnear-phase10-final/browser-libs/lib`. Certificate verification remained enabled.

## Narrow dependency update — frontend/

```sh
npm view cross-spawn versions --json
npm view cross-spawn@7.1.2 engines dependencies --json
npm view cross-spawn@7.0.6 engines dependencies --json
npm audit --json
npm explain cross-spawn
npm update cross-spawn --package-lock-only --ignore-scripts --no-audit
npm ci --ignore-scripts --no-audit --no-fund
npm ls cross-spawn
npm audit
npm audit --omit=dev
```

Only cross-spawn's lockfile version, tarball URL and integrity changed. `package.json` and runtime dependencies were not changed.

## Disposable backend setup

For each fresh database, `CREATE DATABASE fixnear_test_<group>` was executed through `pgserver` on `/tmp/fixnear-pg-phase10`, then:

```sh
cd backend
ALEMBIC_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_<group>?host=/tmp/fixnear-pg-phase10' ../.venv/bin/alembic upgrade head
APP_ENV=test FIXNEAR_PHASE6_ISOLATED=1 \
FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase10-closure/tokens<group>.json \
DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_<group>?host=/tmp/fixnear-pg-phase10' \
../.venv/bin/python -m uvicorn tests.support.phase8_server:app --host 0.0.0.0 --port 8765 --log-level warning
```

Groups actually used: `closure45final`, `closure2789` (catalog/management), `closure89` (matching/HomePassport/auth), `closure10` (Phase 10). Tokens were `tokens45final.json`, `tokens27.json`, `tokens89.json`, `tokens10.json` respectively. API processes were replaced between groups, not pointed at any real database. Phase 9 private-media setup additionally used:

```sh
STORAGE_PROVIDER=local
STORAGE_LOCAL_DIRECTORY=/tmp/fixnear-phase10-closure/objects
STORAGE_SCANNER_MODE=deterministic
# STORAGE_DOWNLOAD_SECRET generated with secrets.token_urlsafe(48), never committed.
```

Existing guarded test harnesses and real application APIs were reused. A test-only TLS proxy forwarded :3443 to Next :3456 and :8443 to API :8765. For legacy dashboard/technician runs it also forwarded TLS :3000 to Next :3456. The local test CA was trusted by Chromium NSS, OS and Node. No `ignoreHTTPSErrors` or certificate-error flags were enabled. The proxy overwrote Host/protocol forwarding headers; trusted-proxy mode applies only to this owned local ingress.

Next production server settings:

```sh
cd frontend
NODE_EXTRA_CA_CERTS=/tmp/fixnear-phase10-final/tls/cert.pem \
FRONTEND_URL=https://localhost:3443 \
FIXNEAR_ALLOWED_HOSTS=localhost:3443,127.0.0.1:3000,127.0.0.1:3456,3456-i3gzchthyjgmhxdujzug1.e2b.app \
FIXNEAR_TRUST_PROXY_HEADERS=true \
FIXNEAR_API_BASE_URL=https://localhost:8443 \
SUPABASE_URL=https://localhost:8443 \
SUPABASE_ANON_KEY=sb_publishable_disposable_offline_test_only \
npm start -- --port 3456
```

The Supabase-named values above point only to the offline local signed-identity bridge. For the three provider-unconfigured auth cases, **omit SUPABASE_URL and SUPABASE_ANON_KEY**, retaining `FRONTEND_URL` and the real local API. No live provider was configured.

## Legacy Playwright profile

Temporary `/tmp/fixnear-phase10-closure/legacy.config.cjs` contained:

```js
const { defineConfig, devices } = require('/home/user/fixnear/frontend/node_modules/@playwright/test');
module.exports = defineConfig({
  testDir: '/home/user/fixnear/frontend/e2e',
  fullyParallel: false, workers: 1, retries: 0,
  reporter: [['list'], ['json', { outputFile: process.env.CLOSURE_JSON }]],
  use: {
    baseURL: 'https://127.0.0.1:3000', ignoreHTTPSErrors: false,
    timezoneId: 'UTC', trace: 'retain-on-failure',
    launchOptions: { executablePath: '/tmp/chromium', args: ['--no-sandbox'] },
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
```

It only supplies the real externally started server, serialized execution, tracing and browser path. No test guards/assertions are replaced. Specs with an explicit HTTPS localhost base keep their own base. Commands below run from `frontend/`, with these common variables:

```sh
export LD_LIBRARY_PATH=/tmp/fixnear-phase10-final/browser-libs/lib
export NODE_EXTRA_CA_CERTS=/tmp/fixnear-phase10-final/tls/cert.pem
```

### Legacy dashboard/technician — 35 passed (34 formerly skipped)

```sh
FIXNEAR_E2E_REAL_DASHBOARD=1 FIXNEAR_E2E_REAL_TECHNICIAN=1 \
FIXNEAR_PHASE4_TOKEN_FILE=/tmp/fixnear-phase10-closure/tokens45final.json \
FIXNEAR_PHASE5_TOKEN_FILE=/tmp/fixnear-phase10-closure/tokens45final.json \
CLOSURE_JSON=/tmp/fixnear-phase10-closure/legacy45final.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase4-dashboard phase5-technician \
--output=/tmp/fixnear-phase10-closure/legacy45final-results
```

### Legacy catalog/management — 12 passed

```sh
FIXNEAR_E2E_REAL_CATALOG=1 FIXNEAR_E2E_PHASE7=1 \
FIXNEAR_PHASE7_TOKEN_FILE=/tmp/fixnear-phase10-closure/tokens27.json \
CLOSURE_JSON=/tmp/fixnear-phase10-closure/legacy27.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase2-homepage phase7-management \
--grep 'actual local BFF|@phase7' --output=/tmp/fixnear-phase10-closure/legacy27-results
```

### Legacy matching/HomePassport — 10 passed

```sh
FIXNEAR_E2E_PHASE8=1 FIXNEAR_E2E_PHASE9=1 \
FIXNEAR_PHASE8_TOKEN_FILE=/tmp/fixnear-phase10-closure/tokens89.json \
FIXNEAR_PHASE9_TOKEN_FILE=/tmp/fixnear-phase10-closure/tokens89.json \
FIXNEAR_PHASE8_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_closure89?host=/tmp/fixnear-pg-phase10' \
CLOSURE_JSON=/tmp/fixnear-phase10-closure/legacy89.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase8-real-matching phase9-homepassport \
--output=/tmp/fixnear-phase10-closure/legacy89-results
```

### Legacy private-media closure — 4 passed

```sh
FIXNEAR_E2E_PHASE9_CLOSURE=1 \
FIXNEAR_PHASE9_TOKEN_FILE=/tmp/fixnear-phase10-closure/tokens89.json \
FIXNEAR_PHASE9_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_closure89?host=/tmp/fixnear-pg-phase10' \
FIXNEAR_PHASE9_OBJECT_DIRECTORY=/tmp/fixnear-phase10-closure/objects \
CLOSURE_JSON=/tmp/fixnear-phase10-closure/legacy9closure.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase9-acceptance \
--output=/tmp/fixnear-phase10-closure/legacy9closure-results
```

### Provider-unconfigured auth — 3 passed

```sh
FIXNEAR_E2E_REAL_AUTH=1 FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase10-closure/tokens89.json \
CLOSURE_JSON=/tmp/fixnear-phase10-closure/legacy6final.json \
npx playwright test -c /tmp/fixnear-phase10-closure/legacy.config.cjs phase6-auth \
--grep 'unconfigured provider|real TLS' --output=/tmp/fixnear-phase10-closure/legacy6final-results
```

### General browser regression — 289 passed, 67 guarded skips

TLS :3000 was stopped before starting the default development server with `FIXNEAR_API_BASE_URL=http://127.0.0.1:8765`, local offline bridge URL/key and `npm run dev -- --port 3000`. This HTTP loopback is the existing development configuration; the real acceptance uses verified HTTPS.

```sh
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium PLAYWRIGHT_CHROMIUM_ARGS=--no-sandbox \
PLAYWRIGHT_JSON_OUTPUT_FILE=/tmp/fixnear-phase10-closure/regression.json \
npx playwright test --workers=2 --reporter=list,json --output=/tmp/fixnear-phase10-closure/regression-results
```

### Dedicated Phase 10 — 4 passed, 44 full axe analyses

```sh
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium PLAYWRIGHT_CHROMIUM_ARGS=--no-sandbox \
FIXNEAR_E2E_PHASE10=1 FIXNEAR_PHASE10_TOKEN_FILE=/tmp/fixnear-phase10-closure/tokens10.json \
FIXNEAR_PHASE10_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_closure10?host=/tmp/fixnear-pg-phase10' \
PLAYWRIGHT_JSON_OUTPUT_FILE=/tmp/fixnear-phase10-closure/phase10.json \
npx playwright test e2e/phase10-lifecycle.spec.ts --workers=1 --reporter=list,json \
--output=/tmp/fixnear-phase10-closure/phase10-results
```

## Other final verification

```sh
# backend/
FIXNEAR_TEST_POSTGRES_URL='postgresql+psycopg://postgres@/fixnear_test_phase10?host=/tmp/fixnear-pg-phase10' \
FIXNEAR_TEST_PG_BIN='/home/user/fixnear/.venv/lib/python3.11/site-packages/pgserver/pginstall/bin' \
../.venv/bin/python -m pytest -q
../.venv/bin/ruff check .
../.venv/bin/python -m compileall -q app migrations tests
../.venv/bin/python -m pip check
# frontend/
npm run test:api
npm run typecheck
npm run lint
FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000 npm run build
npm audit
npm audit --omit=dev
# root/
git diff --check
```
