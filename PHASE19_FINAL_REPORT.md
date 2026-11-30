# Phase19 — production readiness and controlled Pune pilot preparation

**Status: PARTIALLY COMPLETE**

**Release decision: A. NOT READY PUBLIC**

This work prepares and verifies local controls; it does not authorize deployment, real onboarding, home visits, external notifications or financial execution. A real PostgreSQL migration blocker, unverified hosted authentication/infrastructure, storage/scanning limitations and missing operational/legal approvals prevent a public release. A production-mode sandbox frontend preview is not an approved staging or pilot environment. Phases13–17 retain their prior partial status; Phase12 callback/PKCE work is still unfinished.

## 1. Initial state and inspection

- Repository: `/home/user/fixnear`; branch: `arena/ba4a3330-fixnear`; base/unchanged HEAD: `b34d9c9bbbf8acccf499d792960f70fd435cd10d`.
- Initial working tree contained **163 status entries**, with no staged changes. Existing Phase16–18 and older work was preserved. Initial file SHA256 inventory and full status were recorded outside the repository in `/tmp/phase19/baseline.json` and `status-before.txt` before application edits.
- Inspected cumulative status/diff inventory, Phase11 security and Phase12 auth/closure reports, Phase13–18 reports, current auth/BFF/token/role enforcement, models and migration chain, booking/assignment/quote/support/warranty paths, location APIs/UI, persisted notifications and queue leases, private-media lifecycle/provider interfaces, marketplace operations, UI/build configuration and test suites. Historical reports were treated as snapshots, not current proof. This is an engineering readiness review, not an independent penetration test or exhaustive line-by-line security certification.
- Created the prioritized severity/evidence/fix/external-requirement matrix in [`docs/PRODUCTION_BLOCKERS.md`](docs/PRODUCTION_BLOCKERS.md) **before source implementation**.
- Reproduced the carried browser baseline: **234 passed, 7 failed, 5.2m**. Backend baseline: **310 passed**, one pre-existing Starlette/httpx deprecation warning, **38.70s**. Prior Phase18 evidence was 89 mobile / 71 desktop Lighthouse; fresh Phase19 pre-performance-edit measurement was 85 / 73 under the same presets.

No reset, clean, stash, branch switch, staging, commit, push or deployment was performed. No historical migration, Phase13 implementation or unrelated existing file was deleted. New tooling, test database files, reports/traces and raw benchmark artifacts were kept outside Git/inside ignored tool-output locations.

## 2. Safely closed or improved locally

### Seven browser regression blockers

These were stale test contracts, not permission to change business rules to match tests. Unexpected-request and browser-error assertions remain in place.

| Baseline scenario                             | Root cause                                                     | Correction                                                                                                                               |
| --------------------------------------------- | -------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Manual area discovery on narrow viewport      | Obsolete button and result wording                             | Assert actual `Find service areas` / `1 matching service area` semantics; preserve coordinate/body, map/list/profile and overflow checks |
| Explicit granted GPS search                   | Obsolete discovery button selector                             | Correct selector; retain zero-before-tap, explicit GPS/search separation and body-only coordinates assertions                            |
| Unavailable GPS/manual PIN fallback           | Obsolete discovery button selector                             | Correct selector; retain usable manual fallback and exact submitted body assertion                                                       |
| Customer create/review/cancel                 | Strict fixture omitted current technician-location status GET  | Explicit stopped/unavailable/null-coordinate response for the exact location GET contract; retain unexpected-request assertion           |
| Customer rejection/revision/approval workflow | Strict fixture omitted both role-specific location status GETs | Explicit location-status fixtures; preserve approval, mutation/idempotency and transition assertions                                     |
| Technician acceptance/ETA/inspection          | Strict fixture omitted location-sharing GET                    | Explicit stopped/no-coordinate fixture; preserve precise-address gating and ETA/inspection assertions                                    |
| Admin assignment/visit/history                | Obsolete `#admin-booking-main` selector                        | Assert the current `#admin-main` workspace; retain visit/history/internal visibility assertions                                          |

Added one browser test that verifies no GPS on mount or merely enabling sharing, a separate foreground location tap, no background watch, and pause/stop/refresh behavior with exact mutation assertions. Added two no-JavaScript mobile/desktop hero-readability tests. The original production artifact failed both new readability checks, confirming the issue before rebuilding the fix. The retained fix is a scoped `<noscript>` visibility override, not a new animation library or a reduced-motion workaround. Existing JavaScript-enabled entrance behavior and reduced-motion-aware scrolling remain.

### Observability, readiness and deployment gates

- Generate a new unspoofable 32-hex `X-Request-ID` per API request, including errors. Structured access metadata contains only fixed method, matched **route template**, status, duration and correlation ID—not raw URLs, query strings, addresses, resource identifiers, bodies, cookies, passwords, OTPs, tokens, IPs or GPS. Unknown paths log `unmatched`.
- Unexpected errors stay generic; safe exception class and request ID correlate error/access records. Existing logging-safety assertions were retained. Suppress default Uvicorn access/httpx/httpcore logs that can include raw URLs, including child loggers at the configured handler. This is not a universal DLP system: ingress/CDN/provider/DB log policy still requires operational review.
- BFF forwards only fixed-shape API correlation IDs and bounded numeric `Retry-After`; arbitrary upstream headers/values remain excluded. BFF-generated local/config/network errors may have no API correlation ID.
- `/health` and `/api/v1/health` remain stable liveness-only responses. Added `/api/v1/ready`: coarse no-store `ready`/`not_ready`, checking DB connection, expected Alembic revision and limiter operation. Dependency/schema failures return 503 without DSNs, hosts, credentials or stack traces. This rate-limited probe does **not** certify Supabase, storage, mail, backups, monitoring, legal or pilot readiness.
- Added fail-closed production configuration validation before app initialization: recognized environment name, HTTPS origins/provider endpoints, explicit JWT issuer/JWKS, PostgreSQL URL shape, exact backend DNS allowlist, disabled unsupported storage/scanner and no mock-webhook test secret. Existing production Redis-required/startup-ping behavior remains. Hosted staging must use `APP_ENV=production`; URL validation alone does not establish TLS certificates, DB SSL, private ingress or connectivity.
- Configured backend TrustedHost protection, without weakening Next host/Origin/CSRF/proxy rules. Pool settings are bounded per process; PostgreSQL runtime uses UTC, 5s connect/lock timeout and 15s statement timeout. Actual local PostgreSQL runtime connection confirmed UTC / 15s / 5s / pool size 5.
- Prevent the deterministic notification simulation worker from running with `APP_ENV=production`, so it cannot mark real production jobs delivered using a simulation. No external sender or production scheduler was added.

## 3. Real PostgreSQL: important new evidence and unresolved blocker

Obtained PostgreSQL **17.6** binaries outside the repository and resolved their bundled ICU/libpq runtime links locally. The disposable server listened on a Unix socket only, not a TCP port; all data was synthetic. It was stopped after verification.

### Migration results

1. **Fresh `alembic upgrade head` FAILED**, exit 1, at historical `0007_operations`:

   ```text
   column "is_internal" is of type boolean but default expression is of type integer
   is_internal BOOLEAN DEFAULT 0 NOT NULL
   ```

2. PostgreSQL transactional DDL rolled the failed fresh chain back: zero public application tables remained.
3. A separate disposable database successfully upgraded to `0006_homepassport`, downgraded to `0005_location_visits`, and re-upgraded to 0006.
4. **Incremental 0006→head FAILED** at the same 0007 DDL, exit 1; revision stayed at 0006 and no partial operations-audit table remained.
5. At the verified prefix, all **six** seeded services joined valid categories and **zero** constraints were unvalidated. Historical SQLite seed-format FK violations are not proof of equivalent PostgreSQL violations.
6. Alembic reports one head, `0017_marketplace_operations`; PostgreSQL offline full-chain SQL generation passes. Offline compilation clearly did **not** detect the runtime Boolean-default error and is not release evidence by itself.

**Historical migrations were not rewritten, deleted or stamped past.** A forward revision cannot repair DDL that fails before that revision is reached. An explicitly approved, reviewed bootstrap/compatibility repair is needed, followed by full fresh/incremental/rollback rehearsals. `Base.metadata.create_all()` is not an acceptable release workaround. Later migrations, full-chain downgrade and actual hosted migration/backup recovery remain unverified.

### Current-model service/transaction tests

Four opt-in tests ran on real PostgreSQL using randomized, isolated **model-created schemas**, with independent SQLAlchemy sessions/threads. They cover:

- Competing queue claims produce one winner/attempt, expired lease recovery, stale-token completion rejection and valid new-token completion with persisted attempt history.
- Concurrent same-key idempotency returns one resource; the losing mutation rolls back; changed-payload replay conflicts instead of mutating again.
- Two overlapping booking assignments to the same eligible technician serialize: one assignment succeeds, one conflicts, and only one assignment/history event remains.
- Transaction rollback leaves no audit mutation; UTC session storage and a UTC-evening→next-India-date conversion are verified.

These are bounded real concurrency results, **not migration certification**, full-load testing, payment concurrency testing, or proof against every revocation/coverage/quote/cancellation/deadlock race. They do not contact providers or execute financial operations. The test guard rejects remote/non-disposable DB URLs and only allows a `/tmp/` Unix socket with a `fixnear_test_*` database name.

## 4. Security/privacy and business-rule assessment

- Existing signature/issuer/audience/expiry checks, database active-role/status authorization, approved-technician operational guards, ownership and allowed-state transitions remain. Current tests retain customer quote approval as the paid-work gate, eligible assignment, final-active-admin/self-review restrictions, support/internal-note isolation, media ownership and audited privileged mutations/reasons.
- Admin audit sources were traced across account/role, verification, assignment, coverage, support, refund review, media, retry and location access paths. Persisted application histories are not a claim of database-level tamper-proof logging or semantic quality of every operator-written reason. Broader concurrency and operational audit review remain open.
- Supabase password, signup email-code verification/resend, recovery code/reset, refresh/logout and provisioning exist with local mocks. They use POST code entry and `{{ .Token }}` email templates. **No link callback or PKCE initiation/state/verifier/replay flow is implemented.** No live provider/email/template/session-revocation/HTTPS browser compatibility was verified; do not invent callback support or mark Phase12 complete.
- The auth rate gate sees the BFF peer, not the individual browser IP. A real trusted-edge per-client limiter remains mandatory alongside Redis; arbitrary forwarded browser IPs are not accepted as a shortcut. Live Redis, failover, TLS/ACLs and ingress/proxy isolation were not configured here.
- Phase14 location architecture was not redesigned. Discovery centers remain approximate; precise sharing is booking-specific, explicit and foreground-only. Customer/admin reads are audited; pause/stop clear current coordinates; stale reads hide coordinates after five minutes. **Stale hiding is not physical erasure:** retention of stale rows/access audits/backups needs an approved policy and actual operator/scheduler implementation. No background tracking, geocoder or route history was introduced.
- Private media retains intent CAS/reservations, bounded size/MIME/signature checks, safe normalized images/EXIF stripping, quarantine, grant reauthorization, soft deletion and active-claim retention checks. Production cloud adapters are interfaces only, scanner is deterministic local/test only, and current production mode requires disabled storage/scanning. Real provider/scanner/retention/scheduled purge/restore approval is still required; keys alone cannot supply missing adapters. No identity-document collection was enabled.
- Persisted notifications retain recipient isolation, preferences/security-category rules, retry limits, leases and token fencing. External email/SMS/push adapters, provider idempotency/callbacks and actual delivery alerts remain unconnected. Simulated queue completion is not a delivery receipt.
- Refunds remain **review-only**. No real capture/refund/commission/payout/settlement, provider transaction, ledger alteration or unsupported payment record was added. Phase13 implementation was not modified or activated; existing mock-only unit regression tests are not financial launch approval.
- Existing production CSP still permits inline scripts/styles for current Next hydration. Nonce rollout, dependency vulnerability/reproducible-Python-artifact review, independent penetration testing and manual screen-reader/real-device review remain open, not silently certified by passing lint or axe.

## 5. Actual Lighthouse investigation — performance gate remains open

All Phase19 measurements used Lighthouse **13.6.0**, Chromium **158**, production Next.js on `http://127.0.0.1:3000/`, the same mobile/default and desktop presets, simulated throttling, categories performance/accessibility/best-practices/SEO, and the same sandbox Chromium flags. Measurements ran sequentially without the browser/backend suites competing for CPU. These are lab snapshots, not production RUM or a statistically controlled capacity benchmark.

| Artifact / experiment                                         | Mobile performance | Desktop performance | Disposition                                            |
| ------------------------------------------------------------- | ------------------ | ------------------- | ------------------------------------------------------ |
| Phase18 recorded final                                        | 89                 | 71                  | Historical baseline, not rerun claimed as new evidence |
| Phase19 before hero changes                                   | 85                 | 73                  | Fresh comparable baseline                              |
| Eager-opacity experiment                                      | 71                 | 69                  | Rejected: blocking-time regression despite faster LCP  |
| Static critical-panel experiment                              | 74                 | 77                  | Rejected: mobile regression                            |
| Repeat static-panel experiment                                | 75                 | 77                  | Confirmed the tradeoff; not cherry-picked as a success |
| **Retained version: original JS motion + no-script fallback** | **77**             | **73**              | **Target ≥90 not met**                                 |

Every listed Phase19 run scored accessibility **100**, best practices **96**, SEO **100**. Final retained metrics: mobile FCP **1.0s**, LCP **3.5s**, TBT **530ms**, CLS **0**, speed index **1.3s**; desktop FCP **0.3s**, LCP **0.8s**, TBT **740ms**, CLS **0.002**, speed index **0.8s**.

The retained mobile score is below the fresh 85 baseline and the historical 89. **No overall performance improvement or closed performance blocker is claimed.** Blocking time varied across samples; no evidence isolates a causal TBT improvement from the small no-script fallback. Rejected experiments are not present in the final source. The retained change independently addresses the demonstrated no-JavaScript readability defect while preserving Phase18 JS behavior.

Investigation found approximately 53 KiB unused JavaScript across shared client chunks, critical text initially opacity-gated by motion, local preloaded Geist (~70 KB transferred), and hydration/client work. The homepage still needs its interactive search/navigation/FAQ and shared Motion behavior; no bundle-reduction claim follows from changing two wrappers. The art is SVG/HTML/CSS, not an oversized remote hero image; no external font/third-party analytics was added. All measured versions had the same disconnected catalog API **503** and labeled local guide fallback; this contributes a console/best-practices issue and is not a pretend production API success. The API was not mocked to inflate Lighthouse scores.

Further work requires targeted main-thread/bundle profiling, safe client-boundary/lazy-feature changes with accessibility/functional regression checks, stable repeated measurements and an authorized connected staging configuration. Do not remove accessibility or functional controls to reach a score.

## 6. Verification executed

Full-suite browser results below come from the completed final process, not from collection counts. All seven carried failures now pass. The final full suite includes 12 Phase18 automated WCAG/axe page/viewport scans and six shared-workspace viewport cases, plus the existing keyboard, reduced-motion, drawer/dialog, responsive, privacy and error-state coverage. These use controlled API/auth fixtures; they are not a live Supabase-to-hosted-database browser smoke test.

| Check                                                                               | Initial / intermediate                                                                                                          | Final evidence                                                                                     |
| ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Backend full UTC, PostgreSQL tests enabled                                          | Baseline 310 passed / 1 warning; intermediate 340 passed while tests were still being added                                     | **345 passed**, 1 pre-existing warning, **38.84s**                                                 |
| Backend full Asia/Kolkata, PostgreSQL tests enabled                                 | Intermediate 343 passed before final two checks were added                                                                      | **345 passed**, 1 pre-existing warning, **40.23s**                                                 |
| Frontend API/auth/BFF Node tests                                                    | Baseline 71 passed                                                                                                              | **73 passed**, 0 failed, 0 skipped                                                                 |
| Full browser Chromium UTC, dev server                                               | 234 passed / 7 failed, 5.2m                                                                                                     | **242 passed**, 0 failed, **5.5m**, before two no-script cases were added                          |
| Final full browser UTC, production artifact                                         | 241 original scenarios plus 3 added cases                                                                                       | **244 passed**, 0 failed, **2.7m**                                                                 |
| Browser Asia/Kolkata context + process timezone, booking/discovery/no-script subset | Same final production artifact; actual browser timezone explicitly configured                                                   | **13 passed**, 0 failed, **25.8s**                                                                 |
| No-script regression against original production artifact                           | **2 failed** as expected: hero ancestor opacity 0                                                                               | Retained-version results included in final full browser run                                        |
| TypeScript / ESLint / frontend Prettier                                             | Executed again after final source change                                                                                        | **Pass**                                                                                           |
| Production Next build                                                               | One intermediate refactor missed a reduced-motion hook reference; TypeScript rejected it and it was restored before final build | **Pass**; reduced-motion-aware search scrolling retained                                           |
| Ruff                                                                                | Initial new-test authoring/import assertions corrected; use canonical backend working directory                                 | **Pass**: `ruff check app tests migrations`                                                        |
| Ruff format, 12 Phase19 Python files                                                | Scoped to files changed/added in this phase, not a repo-wide format rewrite                                                     | **Pass**                                                                                           |
| Python compileall                                                                   | App, tests and migrations                                                                                                       | **Pass**                                                                                           |
| Alembic head/history/offline PostgreSQL full SQL                                    | One head; SQL generation does not run DDL                                                                                       | **Pass**, not runtime certification                                                                |
| Real PostgreSQL fresh + incremental head migrations                                 | Newly exposed pre-existing 0007 Boolean default defect                                                                          | **Both fail**, explicit release blocker                                                            |
| Real PostgreSQL prefix upgrade/downgrade/re-upgrade and failed-DDL rollback         | Disposable database only                                                                                                        | **Pass through 0006**, not full-chain certification                                                |
| Actual Lighthouse                                                                   | All experiment runs reported above                                                                                              | **77 mobile / 73 desktop**; performance target fails                                               |
| Git whitespace / staged / preservation checks                                       | Baseline hashes retained                                                                                                        | **Pass**; 183 final status entries, 0 staged files, 0 missing initial files; branch/HEAD unchanged |

New backend coverage totals **35 cases**: production/observability/config/worker/pool checks, four PostgreSQL tests and five explicit UTC/India-midnight/leap/year-boundary cases. Existing security/privacy/media/authorization/quote/warranty/support/notification/marketplace regressions are part of both full backend runs, not separate invented pass counts. Early focused-test authoring mistakes (expected queue outcome label, keyword-only assignment call and event type) were corrected to actual service contracts; final negative/rollback/concurrency assertions were retained. A root-directory Ruff invocation also classified imports differently; documented validation runs from `backend/` and passes.

### Reproduction commands and evidence locations

Commands ran in `backend/` unless marked frontend:

```sh
# Disposable local DB URL supplied through FIXNEAR_TEST_POSTGRES_URL, not production.
TZ=UTC python -m pytest -q
TZ=Asia/Kolkata python -m pytest -q
ruff check app tests migrations
python -m compileall -q app tests migrations
alembic heads
alembic history
alembic upgrade head --sql
# Separate disposable databases: actual runtime upgrade head failed;
# upgrade 0006_homepassport / downgrade 0005_location_visits / upgrade 0006_homepassport passed.
```

```sh
# frontend/; full command adds the sandbox Chromium executable/library/flags below.
npm run test:api
npm run typecheck
npm run lint
npm run format:check
# Exact local/preview authorities supplied through FIXNEAR_ALLOWED_HOSTS.
npm run build
TZ=UTC PLAYWRIGHT_TIMEZONE_ID=UTC npm run test:e2e -- --workers=2
TZ=Asia/Kolkata PLAYWRIGHT_TIMEZONE_ID=Asia/Kolkata npm run test:e2e -- \
  e2e/phase8-bookings.spec.ts e2e/location-discovery.spec.ts \
  e2e/phase19-readiness.spec.ts --workers=2
```

Chromium environment: `LD_LIBRARY_PATH=/tmp/al2023/lib`, `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium`, `PLAYWRIGHT_CHROMIUM_ARGS='--no-sandbox --disable-dev-shm-usage --use-gl=angle --use-angle=swiftshader'`. Lighthouse used `CHROME_PATH=/tmp/chromium`, the same library path, `--chrome-flags='--headless --no-sandbox --disable-dev-shm-usage --use-gl=angle --use-angle=swiftshader'`, `--only-categories=performance,accessibility,best-practices,seo`, JSON output and `--preset=desktop` only for desktop. No real provider credentials were used.

Scratch evidence is under `/tmp/phase19/`: baseline/final backend/browser/API/static/build logs, `pg-baseline-migrations.log`, `pg-incremental-failure.log`, prefix migration logs, `pg-runtime-pool.log`, `alembic-offline.sql`, and all `lighthouse-*` JSON/logs including rejected experiments. Large raw artifacts remain outside Git; the durable results, limitations and commands are recorded here.

## 7. Remaining blockers and release decision rationale

| Severity                       | Disposition                                     | Requirement / owner category                                                                                                                                                                               |
| ------------------------------ | ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Critical                       | Open, newly proven pre-existing defect          | Approved historical-bootstrap repair; full real PostgreSQL fresh/current→head/rollback/constraint tests, not stamping or model creation                                                                    |
| High                           | External verification required                  | Approved Supabase project/email templates/confirmation/expiry/recovery/refresh/revocation/provisioning smoke on real HTTPS staging; OTP-only scope decision does not complete historical PKCE requirements |
| Critical for real media intake | Open                                            | Implement and authorize private cloud storage + real scanner, or explicitly exclude real media/document collection from a reviewed pilot; retention/holds/cleanup/restore approval                         |
| High                           | External infrastructure required                | Private ingress/host/origin/TLS/proxy proof, Redis TLS/ACL/outage/failover and trusted edge per-client auth limits                                                                                         |
| High                           | External operations required                    | Actual encrypted backups/PITR/isolated restore drill with approved RPO/RTO, monitoring/paging test, incident/rotation/rollback ownership                                                                   |
| High                           | Partially tested locally                        | Broader assignment eligibility-revocation/coverage/quote/cancellation/deadlock/load/failover review; four bounded concurrency tests are not exhaustive                                                     |
| High                           | Open privacy/retention work                     | Approved stale-location/media/quarantine/audit/backup retention and actual scheduled/operator purge verification                                                                                           |
| High                           | Unconnected by design                           | Real external notification adapters/provider idempotency/scheduler/alerts, if included in scope; no real sends authorized                                                                                  |
| Medium                         | Open measurable target                          | Lighthouse ≥90 not met; retained final mobile score below fresh baseline; profile and validate before claiming improvement                                                                                 |
| Medium                         | Residual security work                          | CSP inline allowance, dependency/reproducible-artifact review, independent security review                                                                                                                 |
| Critical for real-world pilot  | External adult/business/legal approval required | Contract/model/payment/invoice/warranty/complaints responsibilities, approved terms/privacy, qualified adult/operator and legal/finance/safety oversight                                                   |
| Low                            | Human validation outstanding                    | Manual screen reader, real devices/low bandwidth and supervised operational tabletop review                                                                                                                |

The seven browser regressions are closed locally; hosted/provider/legal gates are **not test failures disguised as passes**. No cloud/monitoring/backup/provider/financial success is simulated. No supervised real pilot can be approved merely because a frontend builds.

## 8. Required runbooks and Pune pilot boundaries

- [`docs/PRODUCTION_DEPLOYMENT.md`](docs/PRODUCTION_DEPLOYMENT.md): actual build/start/environment/HTTPS/host/private-ingress contract, probe semantics, sanitized monitoring integration points and release rollback gate.
- [`docs/PRODUCTION_SECURITY_CHECKLIST.md`](docs/PRODUCTION_SECURITY_CHECKLIST.md): local evidence versus unchecked hosted auth/abuse/authorization/privacy/retention/security/incident/secret-rotation requirements.
- [`docs/DATABASE_BACKUP_AND_RECOVERY.md`](docs/DATABASE_BACKUP_AND_RECOVERY.md): observed migration failure, prefix-only evidence, approved RPO/RTO decisions, encrypted backup/PITR design and isolated restore/rollback procedure. No hosted backup/restore is claimed.
- [`docs/PUNE_PILOT_CHECKLIST.md`](docs/PUNE_PILOT_CHECKLIST.md): proposed bounded Pune neighborhoods/categories only, vetted-provider and per-request confirmation, cancellation/support/safety incidents, privacy/terms/legal review and mandatory adult/qualified professional oversight. No actual capacity/coverage/provider counts or automatic onboarding is asserted.

Manual/offline payment does not erase responsibility. The pilot checklist explicitly distinguishes **Managed** versus **Connect** contracting/service-quality, estimate/approval, actual payment recipient/invoice, genuine warranty issuer and complaint handling. The actual operator/provider must agree lawful terms before intake; software labels do not create or disclaim obligations. Money movement stays outside parked Phase13 and outside review-only refund records. No fabricated paid/completed/refunded records, guarantees, ratings, certifications or revenue metrics were introduced.

## 9. Phase19 file scope and preservation

Existing files changed relative to the Phase19 hash baseline (not the much larger cumulative Git diff):

```text
.env.example
README.md
backend/app/api/v1/health.py
backend/app/core/config.py
backend/app/core/errors.py
backend/app/core/logging_config.py
backend/app/db/session.py
backend/app/main.py
backend/app/workers/notification_delivery.py
backend/migrations/README.md
frontend/app/api/backend/[...path]/route.ts
frontend/e2e/location-discovery.spec.ts
frontend/e2e/phase8-bookings.spec.ts
frontend/features/home/HeroVisual.tsx
frontend/features/home/ServiceExplorer.tsx
frontend/playwright.config.ts
frontend/tests/backend-api.test.mjs
```

New Phase19 files:

```text
PHASE19_FINAL_REPORT.md
backend/app/core/observability.py
backend/app/core/production.py
backend/tests/test_postgresql_readiness.py
backend/tests/test_production_readiness.py
backend/tests/test_timezone_boundaries.py
docs/PRODUCTION_BLOCKERS.md
docs/PRODUCTION_DEPLOYMENT.md
docs/PRODUCTION_SECURITY_CHECKLIST.md
docs/DATABASE_BACKUP_AND_RECOVERY.md
docs/PUNE_PILOT_CHECKLIST.md
frontend/e2e/phase19-readiness.spec.ts
```

No Phase13 or historical migration source changed; no Phase14 location architecture rewrite; no package/runtime dependency was added by Phase19. Final hash comparison found exactly 17 changed existing files (listed above), 12 new Phase19 files and zero missing initial files. All other baseline file hashes were unchanged, including parked financial implementation and historical migration source. Final status contains 183 entries and zero staged files; branch/HEAD are unchanged. The substantial pre-existing working tree remains present and unstaged. The only retained live process is the disconnected production-mode frontend preview; the disposable PostgreSQL server was shut down. Real deployment, real provider connection and pilot approval remain future explicitly authorized work.
