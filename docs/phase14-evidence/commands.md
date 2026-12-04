# Phase14 executed commands and isolation

Repository `/home/user/fixnear`; branch `arena/d7c2af62-fixnear`; HEAD `c851a028e9494d48c60a2db042f7a7f58f5e484f`. Initial status saved to `/tmp/phase14-start-status`, original diff to `/tmp/fixnear-phase14/start.patch`, full original docs snapshot to `/tmp/fixnear-phase14/docs-start`. No commit/push/deployment or `.env`/`.env.local`.

## Dependencies and PostgreSQL

```sh
python -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt pgserver
(cd frontend && npm ci)
```

Disposable PostgreSQL uses pgserver's packaged binaries, `cleanup_mode=None`, a Unix socket under `/tmp/fixnear-pg-phase14` and databases named `fixnear_test_phase14_*`. Each real-local profile has its own migrated database and fresh API process. Migrations run with cwd `backend/`:

```sh
ALEMBIC_DATABASE_URL='postgresql+psycopg://postgres@/DATABASE?host=/tmp/fixnear-pg-phase14' ../.venv/bin/alembic upgrade head
```

Final schema head: `0025_booking_communication`. Fresh upgrades, historical data preservation, rollback refusal when communication exists, model/table expectations and PostgreSQL concurrency are tested. The pre-existing Phase12 historical-schema fixture now uses a reflected 0022 booking table rather than inserting the current ORM's new Phase14 column into the old schema. Its original preservation and downgrade assertions remain.

## Backend and static commands

Repository cwd:

```sh
FIXNEAR_TEST_POSTGRES_URL='postgresql+psycopg://postgres@/fixnear_test_phase14_backend?host=/tmp/fixnear-pg-phase14' FIXNEAR_TEST_PG_BIN=/home/user/fixnear/.venv/lib/python3.11/site-packages/pgserver/pginstall/bin .venv/bin/pytest backend/tests -q
FIXNEAR_TEST_POSTGRES_URL='postgresql+psycopg://postgres@/fixnear_test_phase14_backend?host=/tmp/fixnear-pg-phase14' .venv/bin/pytest backend/tests/test_phase14_communication.py backend/tests/test_phase14_postgresql.py -q
.venv/bin/ruff check backend
.venv/bin/python -m compileall -q backend/app backend/migrations backend/tests
.venv/bin/pip check
git diff --check
APP_ENV=test DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase14_real_definitive?host=/tmp/fixnear-pg-phase14' PYTHONPATH=backend .venv/bin/python -m app.workers.location_scheduler --once
```

Frontend cwd:

```sh
npm run test:api
npm run typecheck
npm run lint
npm audit --audit-level=low
npm audit --omit=dev --audit-level=low
FIXNEAR_ALLOWED_HOSTS=localhost:3443,localhost:3000,127.0.0.1:3000,3456-inhojhpmshygf668e7aa6.e2b.app npm run build
```

Final backend result after the additional SQL error-parameter privacy test: **559 passed, one warning, 124.10s**. The engine uses `hide_parameters=True`; a dedicated test asserts private bound text is absent from exception rendering.

No live provider credential is present in these commands. `offline-local-harness` below identifies the existing guarded offline identity bridge, not a calling or live auth provider. Test-storage secrets are explicitly disposable and never production configuration.

## Browser binary and strict TLS

Chromium was installed in scratch through `npm install --prefix /tmp/fixnear-phase14/browser @sparticuz/chromium`. Its executable was extracted to `/tmp/chromium`; bundled `al2023.tar.br` supplied NSS/NSPR libraries extracted to `/tmp/fixnear-phase14/browser-libs/lib`. No application dependency was added for this harness.

OpenSSL generated a disposable three-day CA and a CA-signed leaf with SAN `DNS:localhost,IP:127.0.0.1` under scratch `tls/`. The CA was imported into the test user's NSS trust DB; Node trusted that CA via `NODE_EXTRA_CA_CERTS`. OpenSSL verification passed. Every real-local context retained `ignoreHTTPSErrors:false`; no certificate-error bypass, insecure HTTP client setting or disabled TLS verification was used. Private keys/tokens/traces remain outside Git.

Temporary streaming TLS proxies:
- HTTPS 3443 → internal Next HTTP 3456.
- HTTPS 8443 → internal API HTTP 8765.
- Legacy HTTPS 3000 → internal Next HTTP 3456.

Browser-facing application API calls remain relative same-origin BFF URLs. Loopback upstreams are test-server internals, never browser API targets. API/Next/proxies bind `0.0.0.0`; the exact Arena preview authority was added to the Next allowlist after the initial host-rejection warning, without broadening production host policy.

Next production process (`frontend/`):

```sh
FIXNEAR_ALLOWED_HOSTS=localhost:3443,localhost:3000,127.0.0.1:3000,3456-inhojhpmshygf668e7aa6.e2b.app FIXNEAR_TRUST_PROXY_HEADERS=true FRONTEND_URL=https://localhost:3443 FIXNEAR_API_BASE_URL=https://localhost:8443 SUPABASE_URL=https://localhost:8443 SUPABASE_ANON_KEY=offline-local-harness NODE_EXTRA_CA_CERTS=/tmp/fixnear-phase14/tls/ca.pem npm run start -- --port 3456
```

API template (repository cwd; substitute PROFILE):

```sh
APP_ENV=test LOG_LEVEL=WARNING FIXNEAR_PHASE6_ISOLATED=1 FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase14/tokens-PROFILE.json DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase14_PROFILE?host=/tmp/fixnear-pg-phase14' FRONTEND_URL=https://localhost:3443 PYTHONPATH=backend .venv/bin/uvicorn tests.support.phase8_server:app --host 0.0.0.0 --port 8765 --log-level warning
```

This uses real JWT signature/issuer/audience validation and DB-backed roles. Only test identities/eligibility and the offline identity resolver are seeded. New communication test bookings, assignment decisions, messages, acknowledgements, reports and reviews are created through real BFF/API endpoints, not replaced by message mocks.

## Full general browser regression

General regression used an independent frontend source copy under `/tmp/fixnear-phase14/regression-copy/frontend` to prevent development `.next` files from corrupting the production TLS acceptance build. Only installed dependencies were hard-linked. Source files were copied; backend/venv were linked for existing isolated fixtures. Source hashes document the final copy. Any final changes to guarded communication tests were subsequently executed in the final strict-TLS run.

Separate generic API: port 8766, database `fixnear_test_phase14_generic`, token file `tokens-generic.json`, `FRONTEND_URL=http://127.0.0.1:3001`, no storage settings. General cwd is the independent frontend copy:

```sh
PLAYWRIGHT_PORT=3001 FIXNEAR_API_BASE_URL=http://127.0.0.1:8766 SUPABASE_URL=http://127.0.0.1:8766 SUPABASE_ANON_KEY=offline-local-harness LD_LIBRARY_PATH=/tmp/fixnear-phase14/browser-libs/lib PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium PLAYWRIGHT_CHROMIUM_ARGS=--no-sandbox PLAYWRIGHT_JSON_OUTPUT_FILE=/tmp/fixnear-phase14/general-definitive.json npx playwright test --workers=1 --reporter=list,json --output=/tmp/fixnear-phase14/general-definitive-results
```

Definitive result: **293 passed, 87 profile-guarded skips, zero failures**. Earlier attempts reported 289 passes/four timeouts and 292 passes/one pending-assignment timeout under heavier concurrent compilation/typechecking. No timeout, assertion, guard or security check was relaxed. The complete suite was rerun with one worker and without concurrent typechecking/compilation until it passed cleanly. General development HTTP is not counted as TLS/provider acceptance.

## Guarded regression profiles

All strict profiles use frontend cwd, `NODE_EXTRA_CA_CERTS=/tmp/fixnear-phase14/tls/ca.pem LD_LIBRARY_PATH=/tmp/fixnear-phase14/browser-libs/lib`, one worker, no certificate-error bypass, and JSON/list reporters:

```sh
PLAYWRIGHT_JSON_OUTPUT_FILE=/tmp/fixnear-phase14/PROFILE.json npx playwright test -c /tmp/fixnear-phase14/acceptance.config.cjs SUITES --reporter=list,json --output=/tmp/fixnear-phase14/results-PROFILE
```

`legacy45` instead uses `legacy.config.cjs` with `https://127.0.0.1:3000`. Other profiles use `https://localhost:3443`.

| Profile | Suites / selector | Environment switches |
|---|---|---|
| legacy45 | phase4-dashboard phase5-technician | FIXNEAR_E2E_REAL_DASHBOARD=1 FIXNEAR_E2E_REAL_TECHNICIAN=1; PHASE4/5 token files |
| legacy27 | phase2-homepage phase7-management --grep 'actual local BFF\|@phase7' | FIXNEAR_E2E_REAL_CATALOG=1 FIXNEAR_E2E_PHASE7=1; PHASE7 token file |
| matching | phase8-real-matching phase9-homepassport | FIXNEAR_E2E_PHASE8=1 FIXNEAR_E2E_PHASE9=1; PHASE8/9 token files/database URLs |
| media | phase9-acceptance | FIXNEAR_E2E_PHASE9_CLOSURE=1; PHASE9 token file/database URL/object directory |
| lifecycle | phase10-lifecycle | FIXNEAR_E2E_PHASE10=1; PHASE10 token file/database URL |
| notifications | phase11-notifications | FIXNEAR_E2E_PHASE11=1; PHASE11 token file |
| acceptance | phase12-technician-jobs | FIXNEAR_E2E_PHASE12=1; PHASE12 token file/database URL |
| phase13 | phase13-location | FIXNEAR_E2E_PHASE13=1; PHASE13 token file |
| auth | phase6-auth --grep 'unconfigured provider\|real TLS' | FIXNEAR_E2E_REAL_AUTH=1; PHASE6 token file; Next provider settings omitted |

Token/database/object variable names are `FIXNEAR_PHASEN_TOKEN_FILE`, `FIXNEAR_PHASEN_DATABASE_URL`, `FIXNEAR_PHASEN_OBJECT_DIRECTORY`. Each profile gets its own newly migrated DB and a fresh API process, stopped before the next. Except legacy45/legacy27/auth, API profiles set `STORAGE_PROVIDER=local STORAGE_LOCAL_DIRECTORY=/tmp/fixnear-phase14/objects-PROFILE STORAGE_SCANNER_MODE=deterministic STORAGE_DOWNLOAD_SECRET=local-disposable-phase14-acceptance-only-secret`. This reuses the explicitly isolated Phase9 storage harness, not a live storage-provider acceptance claim.

Auth uses database `fixnear_test_phase14_auth` and a fresh API/token file. Next is restarted with `SUPABASE_URL` and `SUPABASE_ANON_KEY` omitted. No login/recovery success is fabricated: the provider-unconfigured test requires 503 and the two logout cases prove durable bearer-replay revocation.

## Final new Phase14 acceptance

Final fresh DB: `fixnear_test_phase14_communication_complete`; token file `tokens-complete.json`; API template as above. Production Next was rebuilt/restarted after the final epoch/draft and legacy-phone hardening. Command:

```sh
NODE_EXTRA_CA_CERTS=/tmp/fixnear-phase14/tls/ca.pem LD_LIBRARY_PATH=/tmp/fixnear-phase14/browser-libs/lib FIXNEAR_E2E_PHASE14=1 FIXNEAR_PHASE14_TOKEN_FILE=/tmp/fixnear-phase14/tokens-complete.json PLAYWRIGHT_JSON_OUTPUT_FILE=/tmp/fixnear-phase14/phase14-complete.json npx playwright test -c /tmp/fixnear-phase14/acceptance.config.cjs phase14-communication --reporter=list,json --output=/tmp/fixnear-phase14/phase14-complete-results
```

The four widths are 320/390/768/1440. Each case verifies bidirectional messaging, receipt acknowledgement, persisted history, stranger denial, report pause, reasoned admin evidence/review, phone redaction, reassignment isolation/draft clearing, stale-epoch send rejection and terminal contact blocking. Axe and overflow assertions cover customer, technician, stranger error and administrator views. At 320px, the test forwards an actual message request to the real server, checks its 200 commit response, then deliberately drops that response. The client's unchanged retry must leave exactly one persisted message. This is fault injection after a genuine commit, not simulated successful communication.

An early selector included Next's empty route-announcer alert as well as the intended error; it was narrowed to the actual error text without removing its assertion. Another early attempt timed out on a still-loading technician conversation under resource contention. Final changes were rerun with fresh DBs; failed/intermediate attempts are not substituted for final acceptance. Some legacy browser profiles preceded the final narrow communication hardening; the final full backend and new strict-TLS cases cover those final affected paths.
