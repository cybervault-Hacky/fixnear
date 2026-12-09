# Phase 15 CI pre-push remediation — NOT a CI acceptance run

Branch `arena/2f45cbf3-fixnear`, HEAD `5d35534e04f3c30a7d2981b5e86c594aa791381b`. No commit, push, dispatch, deployment or production credentials. `.github/workflows/foundation.yml` untouched. Phase 15 stays **PARTIALLY VERIFIED — ACCEPTANCE BLOCKED**.

## Seven audit findings

1. **FIXED (local import verification):** workflow invokes `PYTHONPATH="$PWD" python ../ops/phase15-ci/seed-identities.py` from `backend/`. `PYTHONPATH="$PWD" .venv/bin/python -c "import runpy; runpy.run_path('../ops/phase15-ci/seed-identities.py')"` successfully imported the helper's backend/test modules without executing its database seeding. CI database setup remains unexecuted.
2. **FIXED (static isolation):** Phase 15 browser tests use dates 15/18/21/24 days ahead for 320/390/768/1440 viewports respectively, avoiding overlapping active assignment windows for the same technician. Serial configuration and assignment/pricing assertions remain. Browser flow unexecuted.
3. **FIXED (fail-closed gate verified locally):** `verify-pytest.py postgres` collects exactly 36 cases from nine PostgreSQL test modules, runs them and rejects any skipped/failed/missing case; `verify-pytest.py all` then runs the full backend suite and rejects every skip. On this sandbox the PostgreSQL gate returned exit 1 with **36 collected / 0 passed / 0 failed / 36 skipped** (expected fail closed; `ci-skip-gate-local.txt`). This is NOT a PG pass. Exact executed/pass/fail/skip counts appear as `GATE ...` in eventual CI logs.
4. **FIXED in bootstrap, runner unverified:** workflow refuses any pre-existing PostgreSQL process or 16/main cluster before package installation; stops only the just-created distribution-managed 16/main if auto-started. `start-postgres.sh` refuses other processes, checks private 0700 `/tmp` socket, disables TCP, verifies no port-5432 listener and verifies postmaster family. Test URL is the generated `fixnear_test_phase15` socket only; existing test fixtures create isolated schemas and backup drill creates generated `fixnear_test_*` databases. Requires genuine runner execution to validate package behavior.
5. **FIXED (static invocation/binding gate):** starts `./node_modules/.bin/next start --hostname 127.0.0.1 --port 3000` exactly once rather than appending to npm's 0.0.0.0 flag; `ss -ltn` must show 127.0.0.1:3000 and reject 0.0.0.0/[::] before browser tests. Not yet executed on runner.
6. **FIXED (fail-closed scaffolding, runtime unverified):** PostgreSQL marker is created before initdb; `stop-postgres.sh` removes partially initialized clusters. Browser root marker, setsid process-group PID files, `stop-browser.sh` trap plus separate `if: always()` step remove services, NSS/system CA and private files. A Chromium negative-TLS test navigates to trusted `https://localhost:3443` with `ignoreHTTPSErrors: false` and asserts that unrelated self-signed `https://localhost:3446` is rejected. Node uses NODE_EXTRA_CA_CERTS; Python SSL_CERT_FILE and system/NSS stores trust the runner CA. No browser or cleanup lifecycle was run locally; eventual cancellation/host failure relies on runner disposal.
7. **FIXED (verified commit identities):** checkout v4, setup-python v5, setup-node v4 references resolved via GitHub API to commit SHAs `11d5960a326750d5838078e36cf38b85af677262`, `a26af69be951a213d495a4c3e4e4022e16d87065`, `49933ea5288caeca8642d1e84afbd3f7d6820020`, pinned with readable version comments. `permissions: contents: read`, manual `workflow_dispatch` only.

## New/modified files in this remediation

Modified: `.github/workflows/phase15-acceptance.yml`, `frontend/e2e/phase15-pricelock.spec.ts`, `ops/phase15-ci/start-postgres.sh`, `ops/phase15-ci/stop-postgres.sh`, `docs/PHASE15_FINAL_VERIFICATION.md`, `docs/phase15-evidence/SHA256SUMS`. New: `ops/phase15-ci/verify-pytest.py`, `stop-browser.sh`, `verify-browser-tls.mjs`, `docs/phase15-evidence/ci-prepush-remediation.md`, `ci-skip-gate-local.txt`, `ci-remediation-backend-local.txt`, `ci-remediation-frontend-local.txt`. All earlier user modifications and untracked files preserved.

## Actually executed locally

- PyYAML parsed the new workflow (**11 steps**) and `bash -n` parsed each inline `run:` plus both `.sh` helpers; `node --check ops/phase15-ci/verify-browser-tls.mjs`, Python compilation and Ruff on new helpers: clean.
- `TZ=UTC backend/.venv/bin/pytest -q tests/test_database_migrations.py`: **7 passed, 1 warning in 18.93s** (SQLite).
- `TZ=UTC backend/.venv/bin/pytest -q -rs`: **539 passed, 36 skipped, 1 warning in 124.58s**; `ruff check . ../ops/phase15-ci`, `compileall`, `pip check`, and `alembic heads` single 0026 head: pass. Raw: `ci-remediation-backend-local.txt`.
- `npm run test:api`: **114 passed, 0 failed**, `npx tsc --noEmit`, `npm run lint`, changed-file Prettier, `npm run build` with exact local allowed-hosts flags: exit 0. Raw: `ci-remediation-frontend-local.txt`.
- `npx playwright test --list e2e/phase15-pricelock.spec.ts`: four tests collected. **No browser test executed**; no PostgreSQL service exists locally.

## Remaining risks for first Actions run

No real Ubuntu runner, PostgreSQL cluster, Node/Chromium CA trust, cleanup-on-failure or backend/browser interoperability has yet executed. Workflow may expose additional failures in migration SQL, seeded account prerequisites, proxies, provider package availability, or accessibility. The new gate will correctly fail rather than accept skipped PG cases. The workflow is **ready to attempt a first manual run after separate commit/push authorization**, not ready for acceptance certification. Only a successful run with zero required skips and passing real browser checks can change Phase 15 status.
