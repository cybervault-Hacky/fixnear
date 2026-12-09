# Phase 15 executed commands

All commands ran on the sandbox execution host inside `/home/user/fixnear` on
branch `arena/2f45cbf3-fixnear` (base commit `5d35534`), with all Phase 15
changes uncommitted in the working tree per the standing no-commit constraint.
Timestamps in the evidence files come from the execution host.

## Environment notes

- Python virtualenv: `backend/.venv` (git-ignored). Created fresh this phase.
- **Dependency pin required in this sandbox:** `pip install "opentelemetry-api==1.45.0"`
  after `pip install -r requirements.txt`. The combination fastapi 0.165.1 +
  opentelemetry-api 1.46.0 makes every `TestClient` request fail with
  `TypeError: get_logger() takes 1 positional argument …` (HTTP 500) inside
  `fastapi/telemetry/_asgi.py`. Proven environment-caused, not Phase 15 code:
  a detached baseline worktree at `5d35534` reproduced 13 failed / 1 passed on
  the untouched Phase 14 booking suite with the same venv, and 14 passed after
  the pin. `pip check` reports no broken requirements. If tests suddenly 500
  again in a fresh venv, re-apply this pin before suspecting Phase 15 code.
- No PostgreSQL server, no browser binaries, and no access to
  `cdn.playwright.dev` exist in this sandbox. PostgreSQL-gated tests skip with
  an explicit reason; the Phase 15 Playwright spec is guarded by
  `FIXNEAR_E2E_PHASE15=1` and was not executed (BLOCKED, documented below).
- `TZ=UTC` is set for every pytest invocation, matching prior phases.

## Backend

```bash
cd backend
TZ=UTC .venv/bin/pytest -q tests/test_phase15_pricelock.py     # 15 passed
TZ=UTC .venv/bin/pytest -q tests/test_database_migrations.py   # 7 passed
TZ=UTC .venv/bin/pytest -q                                      # 539 passed, 36 skipped
TZ=UTC .venv/bin/alembic heads                                  # 0026_pricelock_invoices (head)
.venv/bin/ruff check .                                          # All checks passed
.venv/bin/python -m compileall -q app tests migrations          # exit 0
.venv/bin/pip check                                             # No broken requirements
```

The 36 skips are exclusively PostgreSQL-gated tests requiring
`FIXNEAR_TEST_POSTGRES_URL` (`test_phase7/8/9/11/12/14_postgresql.py`,
`test_postgresql_migrations.py`, `test_postgresql_readiness.py`,
`test_postgresql_backup_restore.py`). None are silently dropped.

OpenAPI registration probe (fastapi 0.165 wraps included routers lazily, so
`app.openapi()` is the authoritative source):

```bash
TZ=UTC .venv/bin/python -c "…app.openapi()… "   # see openapi-routes.txt
# 10 Phase 15 operations under /api/v1
```

## Frontend

```bash
cd frontend
npx tsc --noEmit                                   # exit 0
npm run lint                                       # exit 0
npm run test:api                                   # 114 passed (108 existing + 6 new)
node --test tests/pricing-api.test.mjs             # 6 passed
npx prettier --ignore-path ../.prettierignore --check <touched files>   # exit 0
FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000 NEXT_TELEMETRY_DISABLED=1 npm run build
# ✓ Compiled successfully; /admin/pricing and /admin/invoices in the route manifest
```

`npm run format:check` reports one pre-existing warning in
`e2e/phase3-services.spec.ts`, verified against `git show HEAD:frontend/e2e/phase3-services.spec.ts`
at the base commit; that file is untouched by Phase 15 and was left as-is.

## Guarded browser acceptance (NOT executed — BLOCKED)

`frontend/e2e/phase15-pricelock.spec.ts` is written and type-checks, but was
not run: it requires `FIXNEAR_E2E_PHASE15=1`, a real isolated harness token
file (`FIXNEAR_PHASE15_TOKEN_FILE`), a real TLS stack on `https://localhost:3443`,
FastAPI on PostgreSQL, and a real Chromium browser. None exist here. Running it
anywhere in this sandbox would produce skips or fabrications, so no pass is
claimed. It exercises, at widths 320/390/768/1440: booking → assignment →
inspection → itemized quote with seller-disclosed parts → estimate breakdown →
stranger 404 → approval → confirmed breakdown → re-approval 409 → revision
without reason 422 → audited revision → invoice generation + replay → credit
note → customer-visible invoice → platform-fee rule enablement → discount rule
422 `discount_rule_reserved` → pricing audit history → axe accessibility scan.