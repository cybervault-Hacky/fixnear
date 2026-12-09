# Phase 15 CI acceptance harness — implementation, not execution

Status: **PARTIALLY VERIFIED — ACCEPTANCE BLOCKED.** Branch `arena/2f45cbf3-fixnear`, base HEAD `5d35534e04f3c30a7d2981b5e86c594aa791381b`; existing changes and `foundation.yml` preserved, no commit/push/dispatch/deployment. This workflow exists only in the local working tree and **has NOT run on GitHub Actions**. Do not treat test collection or the local SQLite suite as browser/PostgreSQL acceptance.

## Files added/changed for this harness

- `.github/workflows/phase15-acceptance.yml` (new): manual-only dedicated Ubuntu 24.04 job, PostgreSQL 16 server/client, Python 3.11, Node 22 (`.nvmrc`), locked npm Playwright 1.65.1 + its Chromium, full backend including PostgreSQL-gated tests, frontend API/static/build and the genuine guarded browser suite, followed by Phase 8 booking browser regressions. Failure is not skipped or hidden.
- `ops/phase15-ci/start-postgres.sh`, `stop-postgres.sh` (new): runner-owned cluster with private `/tmp/` Unix socket, no TCP, `fixnear_test_phase15`, pg_dump/pg_restore, verified cleanup. Refuses non-CI/root/unsafe paths. PostgreSQL migration tests independently create/drop schemas, and backup drill creates/drops only generated test databases.
- `ops/phase15-ci/seed-identities.py` (new): four synthetic DB identities, actual migrated `ac-repair` catalog, RSA-signed tokens stored mode 0600 outside checkout; no credentials in source. `tls-gateway.py` (new): local TLS gateway for Next, FastAPI and synthetic identity service; JWKS exposed separately; `/auth/v1/user` validates JWT signatures, claims and synthetic subjects. `verify-harness.py` (new): validates CA-trusted TLS, valid JWT acceptance, tampered JWT rejection at identity and backend. FastAPI performs its own independent JWKS signature validation.
- `backend/tests/test_postgresql_migrations.py`: its literal expected HEAD was `0025_booking_communication`, while `alembic heads` prints `0026_pricelock_invoices`. Corrected the expected revision, no guard or assertion removed. The stale mismatch was confirmed statically; **the PostgreSQL test has not yet run to prove all cases pass**.
- `frontend/playwright.config.ts`: when the guarded Phase 15 suite runs, do not spawn the HTTP development webServer over the already-running production BFF. Other browser suites preserve their existing dev-server behavior.
- `frontend/e2e/phase15-pricelock.spec.ts`: serialize the four shared-rule-mutating viewport tests and restore the platform-fee rule after verifying PriceLock immutability. Original HTTPS, role, CSRF, axe and invoice assertions remain.
- `docs/PHASE15_FINAL_VERIFICATION.md`, this file and SHA256SUMS: status and evidence only. `.github/workflows/foundation.yml` unchanged.

## Security boundaries

The workflow is manual dispatch only. Its PostgreSQL cluster has an owner-only `/tmp` socket and no TCP listener, its URL must pass existing disposable-database guards, and its cleanup runs even after test failure. TLS generates a short-lived local CA and localhost SAN cert in a private runner directory; installs CA into system and NSS stores, sets Python/Node trust, and leaves `ignoreHTTPSErrors: false` in Playwright. Next runs in production mode for genuine `__Host-` cookies behind the localhost TLS gateway; its existing exact host/Origin and CSRF checks remain. The synthetic identity endpoint verifies real RSA-signed JWTs; no dependency overrides are used in browser tests. All private keys and tokens are generated on the ephemeral runner outside Git, removed after the browser step, never uploaded as artifacts. The workflow makes **no** provider, live payment or production database call. GitHub-hosted runner disposal is additional cleanup; no test log or trace is uploaded automatically.

## Local commands genuinely executed (not PostgreSQL/browser acceptance)

1. `python3 -m venv backend/.venv` and `backend/.venv/bin/pip install -q -r backend/requirements-dev.txt 'opentelemetry-api==1.45.0' pyyaml`; `npm ci --no-audit --no-fund` in frontend. Dependency directories are ignored.
2. PyYAML parsed the new workflow; `bash -n ops/phase15-ci/*.sh`; `python3 -m compileall -q ops/phase15-ci`; Ruff checked all new Python helpers and the changed PostgreSQL test: clean.
3. `TZ=UTC backend/.venv/bin/pytest -q tests/test_database_migrations.py`: **7 passed, 1 warning in 16.95 s** (SQLite).
4. `TZ=UTC backend/.venv/bin/pytest -q -rs`: **539 passed, 36 skipped, 1 warning in 129.38 s** (the 36 still require PostgreSQL); raw `ci-harness-local-backend.txt`.
5. `backend/.venv/bin/ruff check . ../ops/phase15-ci`: all checks passed; `pip check`: no broken requirements; `alembic heads`: single `0026_pricelock_invoices` head.
6. `npx prettier --ignore-path ../.prettierignore --check e2e/phase15-pricelock.spec.ts playwright.config.ts`: clean; `npx tsc --noEmit`: exit 0; `npm run lint -- --quiet`: exit 0; `npx playwright test --list e2e/phase15-pricelock.spec.ts`: 4 collected (not executed).
7. `npm run test:api`: **114 passed, 0 failed**; TypeScript, lint, production build with `FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000 NEXT_TELEMETRY_DISABLED=1`: exit 0. Raw `ci-harness-local-frontend.txt`.

## Still unverified

This sandbox lacks PostgreSQL server, browser binaries and requisite shared libraries; none of the 36 PostgreSQL-gated tests, real PG migration/backup/restore, browser → BFF → API → PG, four-width axe, or real browser regressions have executed. The new manual workflow cannot run on GitHub until these uncommitted changes are committed/pushed with separate authorization; it has not been triggered. CI runs may reveal fixture/configuration defects requiring further narrowly scoped fixes; **do not mark Phase 15 accepted** on the strength of workflow creation or static checks alone.
