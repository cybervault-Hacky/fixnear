# Phase 1 final verification and closure

Date: 2026-11-30 UTC. Scope: existing project foundation only.

**Decision: COMPLETED AND VERIFIED for Phase 1's local foundation acceptance.**
This is not production readiness, hosted-provider certification, approval of legacy
demo features, or authorization to start another phase/deploy. GitHub-hosted CI
execution remains NOT VERIFIED; the acceptance requirement here is local validation
of the CI configuration, not publication.

## Repository and preservation

Repository `cybervault-Hacky/fixnear`, root `/home/user/fixnear`, branch
`arena/7d337823-fixnear`, HEAD
`691538b43f42a326912d4fde683275ba655e0269`.

Initial working tree: six modified files and five new files from the previous
Phase 1 implementation. All 461 initial nonignored files were SHA-256 inventoried
before verification. This execution changes no application, test, workflow,
configuration, dependency-manifest or migration-revision files. Only this report
is added. No commit, push, deployment, production database access or external
service mutation occurred. Temporary tools/artifacts live in ignored `.venv` or
`/tmp`, not project dependency declarations.

## Executed results

| Check                                                     | Result                                              |
| --------------------------------------------------------- | --------------------------------------------------- |
| Full backend with real local PostgreSQL and dump/restore  | **401 passed, 0 failed, 0 skipped**, 61.49 seconds  |
| Previously skipped PostgreSQL subset                      | **24 passed** as part of that full run              |
| Frontend Node API/auth/BFF suite                          | **84 passed, 0 failed, 0 skipped**, 1.547 seconds   |
| Playwright discovery                                      | **244 tests in 11 files**                           |
| Playwright full browser run, UTC                          | **244 passed, 0 failed, 0 skipped**, 3.2 minutes    |
| ESLint                                                    | PASS                                                |
| Production Next build                                     | PASS                                                |
| TypeScript                                                | PASS                                                |
| Ruff with project-local config                            | PASS                                                |
| Python compileall                                         | PASS                                                |
| pip dependency check                                      | PASS                                                |
| Alembic heads/history                                     | PASS, single head `0018_operations_boolean_default` |
| Workflow YAML parse and local safety/structure assertions | PASS                                                |
| Prettier workflow/developer-guide syntax/style check      | PASS                                                |

Backend warning: Starlette/httpx TestClient deprecation. No assertion was weakened,
no test was deleted, and no dependency was upgraded to hide the warning.

Runtime versions: Python 3.11.2, Node 22.22.3, npm 10.9.8, Next 16.4.6,
Playwright 1.65.1, Chromium 158.0.8127.0, PostgreSQL/pg_dump/pg_restore 16.2.

## PostgreSQL isolation and recovery evidence

No server/client tools were initially installed. Installed `pgserver==0.1.4` into
the ignored verification virtual environment, not requirements, to obtain actual
PostgreSQL binaries. Initialized a fresh mode-0700 directory under
`/tmp/fixnear-phase1-pg-*`, with a private Unix socket and TCP disabled
(`listen_addresses=''`). Trust authentication applies only to this disposable,
OS-user-restricted test socket; it is not production configuration.

Only database `fixnear_test_phase1` and fixture-generated test schemas/databases
were used. Existing fixture guards required a `fixnear_test_*` name, no remote
host, and a `/tmp/` socket. No hosted Neon/Supabase database was contacted.

The 24 cases comprise 19 migrated-schema cases (including reused imported
concurrency assertions), four existing model-schema PostgreSQL cases and one
real dump/restore case. The full suite also covers Alembic cleanup, sessions,
production docs routes, redacted logs, liveness/readiness and production guards.

Restore evidence:

- 51 tables, 546 columns, 301 constraints and 160 indexes compared.
- Row hashes and structural schema match after restore.
- Restored uniqueness, foreign-key and check violations verified.
- Restored health returned 200; readiness returned ready; unauthenticated private
  route returned 401.
- Custom-format dump: 192631 bytes; SHA-256
  `bc9116b19d7145a5318655aaba7cece732132e2495d5a2e8879d948864a3613b`.
- No generated test schemas or backup/restore databases remained after fixtures.

The server was stopped after verification. These finite local tests do not prove
hosted grants/TLS, backup retention/PITR, production load or all race interleavings.

### Reproduce on a disposable local target

With PostgreSQL binaries available, from the repository root:

```sh
# Only creates a NEW private test cluster. Never point these at an existing DB.
ROOT=$(mktemp -d /tmp/fixnear-phase1-pg-XXXXXX)
chmod 700 "$ROOT"
mkdir "$ROOT/socket"
# PG_BIN must name the approved local PostgreSQL binary directory.
"$PG_BIN/initdb" -D "$ROOT/data" -A trust --no-locale -E UTF8
# Run in a separate managed terminal/process, not as production infrastructure:
"$PG_BIN/postgres" -D "$ROOT/data" -k "$ROOT/socket" -p 55432 \
  -c listen_addresses='' -c unix_socket_permissions=0700
```

In the test terminal, using that same ROOT/PG_BIN:

```sh
"$PG_BIN/createdb" -h "$ROOT/socket" -p 55432 fixnear_test_phase1
cd backend
APP_ENV=test \
FIXNEAR_TEST_POSTGRES_URL="postgresql+psycopg:///fixnear_test_phase1?host=$ROOT/socket&port=55432" \
FIXNEAR_TEST_PG_BIN="$PG_BIN" \
FIXNEAR_BACKUP_EVIDENCE_PATH="$ROOT/backup-evidence.json" \
../.venv/bin/python -m pytest -q -p no:cacheprovider
```

The existing tests perform rollback/schema/database cleanup only on their guarded
fixtures. Stop the owned cluster after the test. Do not replace the URL with a
hosted or existing application database.

## Browser environment and installation findings

The standard `npx playwright install chromium` command failed: TLS connections to
`cdn.playwright.dev` reset (`ECONNRESET`). The installer requested Chrome for
Testing 159.0.8154.6; that pinned browser remains unavailable here.

Used the project's existing `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` option instead:
installed `@sparticuz/chromium@158.0.0` only under `/tmp/fixnear-phase1-browser`.
Initial package loading needed its ESM entry; the first launch also identified
missing NSS/NSPR libraries. Extracted the package's bundled `al2023.tar.br`
libraries, then successfully launched Chromium 158.0.8127.0.

The successful suite used only these additional flags:
`--no-sandbox --disable-dev-shm-usage --use-gl=angle --use-angle=swiftshader`.
No disable-web-security, certificate bypass or assertion bypass was used. Sandbox
relaxation is confined to this isolated local test process, not app configuration.
This is supported external-browser verification, not certification of Playwright's
unavailable pinned Chromium 159 binary, every browser, or physical Android devices.

The local production frontend had no runtime env files or provider/database
credentials. Existing browser tests use isolated route fixtures and local UI.
No real bookings, payments, mail or production customer data were used. The
frontend process was stopped after verification. Its preview-host warning on the
first launch was fixed by adding the exact sandbox authority to the temporary
runtime host list; no source config or host validation was weakened.

### Browser commands executed

```sh
# frontend/: failed because the CDN was unreachable
npx playwright install chromium

# repository root: temporary tooling, no manifest/lockfile changes
npm install --prefix /tmp/fixnear-phase1-browser --no-save \
  --package-lock=false --ignore-scripts --no-audit --no-fund @sparticuz/chromium
```

For deterministic reuse pin the temporary package to `@sparticuz/chromium@158.0.0`.
The package's exported `inflate()` and `executablePath()` helpers extracted the
binary, fonts, SwiftShader and AL2023 libraries. With the built frontend already
running locally on port 3000, the full suite command was:

```sh
# frontend/ (the temporary exact preview host was also allowed in this run)
LD_LIBRARY_PATH=/tmp/al2023/lib \
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium \
PLAYWRIGHT_CHROMIUM_ARGS='--no-sandbox --disable-dev-shm-usage --use-gl=angle --use-angle=swiftshader' \
PLAYWRIGHT_TIMEZONE_ID=UTC \
FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000,3000-ijfauaqm9b1f7y05k8jnt.e2b.app \
npm run test:e2e -- --workers=2
```

## CI configuration review

Inspected `.github/workflows/foundation.yml` and parsed it using PyYAML's BaseLoader
(to preserve the GitHub Actions `on` key). Local assertions verified:

- Triggers: push, pull_request, workflow_dispatch.
- Two independent ubuntu-latest jobs; no unmet `needs` dependency.
- Python 3.11; Node 22 from root `.nvmrc`.
- Correct backend/frontend working directories and lock/cache paths.
- Backend installs requirements-dev, checks dependencies, compiles, lints, tests.
- Frontend uses npm ci, Node tests, ESLint, build, then typecheck.
- Backend test DB/Redis/PostgreSQL opt-in values are empty; no production secrets.
- Permissions: contents read only. No deployment/publishing commands.

This was YAML parsing, explicit local contract assertions and manual command
review, not actionlint or an actual GitHub runner. Local equivalent checks passed.
**GitHub-hosted execution: NOT VERIFIED**, since commits/push/publication were not
authorized. Its backend job intentionally skips PostgreSQL without an opt-in local
service; that scope is documented and does not imply hosted database verification.

## Other executed checks

```sh
# root
.venv/bin/ruff check --config backend/ruff.toml backend
.venv/bin/python -m compileall -q backend/app backend/migrations backend/tests
.venv/bin/python -m pip check
node frontend/node_modules/prettier/bin/prettier.cjs --check \
  .github/workflows/foundation.yml docs/PROJECT_FOUNDATION.md
# backend/
../.venv/bin/python -m alembic heads
../.venv/bin/python -m alembic history
# frontend/
npm run test:api
npm run lint
NEXT_TELEMETRY_DISABLED=1 FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000 npm run build
npm run typecheck
npm run test:e2e:list
```

## Acceptance and residual boundaries

All mandatory Phase 1 **local foundation** criteria are supported: preserved
architecture, environment guards, actual PostgreSQL migrations/restore,
transaction/session tests, engine failure cleanup, production docs restriction,
redacted error logs, health/readiness, test infrastructure, developer commands,
full browser execution, locally validated CI, and no introduced regressions.

Not verified and not prerequisites claimed complete by this report:

- GitHub-hosted workflow execution: requires separately authorized publication/run.
- Hosted Auth, PostgreSQL/Neon, Redis, map/storage/notification/payment providers:
  require authorized real-provider configuration and phase-specific acceptance.
- Actual Android hardware and other browsers: require additional device/browser QA.
- Production TLS/roles/backups/monitoring/operations: require release-phase evidence.

Legacy demo customer/technician workspaces and simulated finance remain in the
repository, unchanged as instructed. Passing tests of their labeling/UI does not
make those real product features, certify them as compliant with the permanent
no-demo standard, or complete their future roadmap phases. No fake production
functionality was added or expanded by this verification.
