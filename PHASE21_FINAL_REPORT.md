# Phase21 — Production infrastructure, staging and MVP release preparation

**Status: PARTIALLY COMPLETE**\
**Release decision: A. NOT READY FOR STAGING.**\
**Is hosted staging genuinely usable? NO.** No authorized deployment target, application provider credentials or verified hosted stack is available. No deployment was performed. Local preview and green tests are not hosted readiness.

Assessment date: 2026-11-28 UTC (session date; sandbox log clock differs). Phases19/20 and Phases13–17 retain their prior PARTIALLY COMPLETE status.

## 1. Mission outcome

Completed locally:

- Rechecked Phase20's narrow 0007 Boolean repair and forward0018. **No migration file/history is changed in Phase21.** Added the missing explicit already-at-0007 upgrade case with true/false audit preservation.
- Resolved the Phase20 **local** pg_dump/pg_restore tooling gap and performed actual isolated database backup/restore, data/schema comparison and application connectivity checks. The drill passes in both full backend timezone runs.
- Prepared nonroot staging Dockerfiles/Compose, separate runtime/migration credentials, private CA mount, mandatory production startup guards, secret-excluding build context, blank provider templates and optional monitoring/probe/alert templates. **No Docker engine/image/hosted deployment was tested or started.**
- Prepared precise infrastructure inventory, provider/Auth configuration instructions, deployment/rollback steps, disabled-media scope, backup policy/restore instructions and synthetic customer/technician/admin acceptance checklist.
- Corrected one inherited ambiguous dashboard browser locator without changing UI or removing any validation/security assertion. Final full browser reruns pass in both timezones; the initial failure is retained below.
- No product feature, payment/ledger, location redesign, dependency upgrade or visual polishing was introduced. Product application source is unchanged.

## 2. Repository safety and exact file scope

Initial branch **arena/ba4a3330-fixnear**, HEAD **b34d9c9bbbf8acccf499d792960f70fd435cd10d**; **194 full working-tree status entries**, **0 staged**, **430 existing files hashed** before changes. Inspected full status, Phase20 report, migration0007 diff, revision0018, production guards, architecture/env/auth/media/notification/observability/deployment/recovery code and reports. Raw initial status/hash inventory: `/tmp/phase21/status-before.txt`, `/tmp/phase21/baseline.json`.

Preservation compares against the start-of-Phase21 inventory, not just HEAD. All original migration bytes (including0007/0018), parked payment/mock/ledger-pattern files and Phase14 product code remain unchanged. No existing modified/untracked/deleted work was discarded. No branch switch/reset/clean/stash/stage/commit/push/deploy occurred. Final exact delta and preservation checks are appended below. The disposable server was stopped after verifying all owned backup/restore databases and test schemas were removed; the local frontend preview remains, not a deployed staging stack.

### Existing file changes

1. `backend/tests/test_postgresql_migrations.py`: add supported already-applied0007 starting point and preserve explicit true/false audit data through head. Existing assertions retained.
2. `frontend/e2e/dashboard.spec.ts`: scope saved name/email assertions to the labelled **Profile summary** region instead of global duplicate text / email `.first()`. Validation/save/cancel/persistence assertions remain; no UI changed.

New files: five requested documents; `.dockerignore`; staging Dockerfiles/entrypoints/healthcheck/Compose/env/monitoring templates; real PostgreSQL backup/restore regression and six entrypoint/template safety cases. Full enumerated list appears in the final appendix.

## 3. Infrastructure inventory and actual external checks

Authoritative detailed table: **docs/PRODUCTION_ENVIRONMENT_SETUP.md**. It covers current implementation, configuration/credential presence, actual connectivity, remaining setup and staging/public impact for frontend/backend hosting, PostgreSQL, Supabase, Redis, private storage, scanning, maps, monitoring, backup, domain/HTTPS and notifications.

Presence-only checks found **no** DATABASE_URL, ALEMBIC_DATABASE_URL, SUPABASE_URL/ANON_KEY/JWKS, RATE_LIMIT_REDIS_URL, map key, monitor DSN or frontend/backend API origin in the supplied process environment; no root `.env`, frontend `.env.local` or `.env.production`. This does not imply the operator has no provider accounts; none were supplied/authorized here. Repository GitHub access is not deployment permission.

### Actual connectivity classification

| Target                                          | What actually happened                                                                                         | Classification                                             |
| ----------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| Disposable PostgreSQL17.6                       | Real socket connections, migrations, independent-session races, actual backup/restore, restored app DB queries | VERIFIED LOCALLY ONLY                                      |
| Local production Next preview                   | Real HTTP page/bundle/browser requests, exact preview Host accepted                                            | LOCAL PREVIEW, NOT HOSTED STAGING                          |
| Supabase Auth/JWKS/mail                         | No authorized test project or values; no provider call attempted                                               | UNVERIFIED / BLOCKED                                       |
| Hosted database/Redis/object store/scanner/maps | No approved target/credential, no connection attempted                                                         | UNVERIFIED / BLOCKED; optional maps and uploads remain off |
| Hosted TLS ingress/DNS/monitoring/backup        | No authorized deployment/provider target or alert route                                                        | UNVERIFIED / BLOCKED                                       |
| GitHub/npm/PyPI                                 | Temporary tool download/package metadata only                                                                  | TOOLING ACCESS, NOT APPLICATION INTEGRATION                |

Outbound network is limited to approved code/package hosts in this sandbox; hosted provider checks must run in the authorized target/CI with actual permitted networking and privately injected test credentials. No credential should be pasted in chat/source, and no auth bypass is used to make the preview look functional.

## 4. PostgreSQL and successful local backup/restore

### Migration compatibility recheck

0007 retains the Phase20 documented published-history exception: `sa.false()` instead of PostgreSQL-invalid integer DEFAULT0, same revision/dependency/type/nullability. 0018 still descends from0017 and normalizes only the Boolean default, no UPDATE/backfill. Downgrade0018 intentionally retains the equivalent valid false default. See `docs/MIGRATION_COMPATIBILITY.md`; no second history rewrite.

Actual fresh `alembic upgrade head` succeeds0001–0018; current/head/history agree on **0018_operations_boolean_default**. Dedicated migration fixture tests base,0001,0006,**0007**,0016,0017,current starts, existing account/audit values, omitted false default, indexes/FKs/constraints, injected transactional failure/retry, safe downgrade/reupgrade and app startup. Independent sessions exercise idempotent booking creation/rollback, overlapping assignment, event replay/conflict, concurrent cancellation/version writes, queue claims/recovery/expired leases and final-active-admin protection.

Server17.6, UTF8, UTC, Unix socket only `/tmp/phase21-pg-socket`, port55434, database `fixnear_test_phase21`; TCP disabled. Fresh catalog contains the six requested slugs; no unvalidated public constraints. Original migration files are byte-identical to Phase21 initial inventory.

### Actual dump/restore evidence

Original embedded binaries/system lacked dump/restore tools. Obtained temporary **@serve-tools/postgres-linux-x64-gnu@0.1.0** client archive; SHA-512 matches registry integrity. Tools report **pg_dump18.4 / pg_restore18.4**; recreated missing local libpq soname link. This temporary tool provenance is not a production supply-chain approval. No application dependency/binary was added to Git.

New test creates two random, guarded disposable databases; migrates source through Alembic; creates synthetic customer/profile, booking/address snapshot/event, in-app notification/queue entry and true/false audit values; dumps custom archive; restores into the other empty database with error-stop/single transaction. No payment or ledger record/external message is created. It compares:

- **51 tables**, all row counts and canonical row SHA-256 digests.
- **546 columns**, type/nullability/default metadata.
- **301 constraints** and **160 indexes**, stable catalog structure/validity/FK actions.
- Actual restored unique/FK/check rejections23505/23503/23514, rolled back in savepoints; row snapshots still unchanged.
- Revision0018, preserved booking, repeat-upgrade no-op, real restored app initialization/lifespan: health200, ready, six-service catalog, unauthenticated private route401.

Both full backend timezone runs performed and passed this drill. Latest India-run custom archive: **197477 bytes**, SHA-256 **d29b98290763ba712d36aaf39b2ee1e92262798945f86742456e5e5f010195af**. Archives are temporary synthetic data outside Git; no durable customer backup is implied. Sanitized evidence `/tmp/phase21/backup-utc.json`, `backup-india.json`; procedure/limits in **docs/BACKUP_RESTORE_VERIFICATION.md**.

### Investigated intermediate failures and limits

- Initial disposable cluster accidentally SQL_ASCII: psycopg returned bytes and SQLAlchemy version parsing failed before migrations. Created a new isolated UTF8 cluster; no application change/test deletion.
- First restore subprocess succeeded and row hashes matched, but raw deparser-text equality failed because dump/reparse normalized array casts in check/index expressions. Comparator now checks stable schema metadata/columns/defaults and real constraint rejections while retaining strict row equality. It does not claim arbitrary SQL expressions are byte-identical/equivalent. Existing negative tests are retained.
- Source compile/tool exploration was abandoned in favor of available temporary native clients; no app build dependency was added.
- Local test identity is privileged socket trust on disposable databases, **not** production role/CA/ACL/PITR verification. `--no-owner --no-privileges` does not restore/certify actual grants/RLS/extensions. Auth identities/object-store bytes are separate recovery domains. Tiny synthetic restore timings are not hosted RPO/RTO evidence.

**Hosted backup readiness remains UNVERIFIED.** Proposed daily encrypted backups, seven daily/four weekly retention, approved PITR/restore cadence and written recovery objectives are proposals only—no scheduler/provider/retention policy is activated. Require a qualified owner, encryption/keys, representative isolated hosted restore and measured objectives before real records. Never destructively test a production target.

## 5. Staging preparation, security and disabled scope

`deploy/staging/compose.yaml` publishes no ports and has no gateway/provider provisioning. It separates DDL/runtime env files, mounts an approved PG CA read-only, runs nonroot containers/read-only roots/limited tmpfs, drops capabilities and includes a backend readiness check. Actual TLS gateway, egress, backend isolation, CA files and hosted services still must be supplied/tested. Frontend calls the configured **HTTPS API origin**; browser BFF calls stay relative. Never replace it with browser localhost or weaken HTTPS.

Both container entrypoints enforce current production validators **before** executing a server/migration command. This closes Phase20's manual-only frontend-gate gap for this prepared container path; native deployments must still explicitly run the documented guard. Empty templates fail with exit2, no network/provider request. Tests prove entrypoint sequencing fails closed; test stubs are not integrations. Exact host/origin/CSRF, Secure HttpOnly Strict __Host- cookies, DB role/status/approved-tech checks, final admin, meaningful audits, generated request IDs/coarse errors and bounded pool/rate behavior are retained.

**Docker/Compose not installed here:** static YAML/JSON/shell checks and native builds pass, but image pull/build/boot/read-only/cache/CA/network/health acceptance was NOT RUN. Base image digests/Python requirement ranges remain unpinned production artifact debt. Do not call prepared containers production-certified.

- **Supabase UNVERIFIED:** exact server password/signup/email-code verification/recovery/refresh/logout and fixed role provisioning instructions are in environment setup. No callback/PKCE/OAuth/magic-link route was added/claimed. Real HTTPS templates/mail/signing/key rotation/provider failure/session revocation/role/suspension tests and approved auditable initial test-admin grant remain required.
- **Storage/scanning disabled:** no real production adapter/scanner, no unsafe uploads/identity collection. Local Phase16 lifecycle tests cover reservation/expiry/size/signature/quarantine/private authorization/deletion/holds/cleanup, not real malware scanning. Actual adapter/scanner or explicit scope exclusion is required.
- **Redis unverified:** production authenticated verified TLS Redis/startup ping/shared counter/outage is required. Local fail-closed/rate tests and real PG lease/retry/dedup races pass, not a deployed Redis claim. Edge per-client auth protection remains necessary.
- **Notifications:** persisted in-app only; no external email/SMS/push, no simulation worker in staging/production. Supabase authorized test mail would be a separately approved future Auth check.
- **Maps:** key absent, keep manual area/PIN + schematic fallback; no map/provider or background-location claim. Phase14 unchanged; stale hiding is not physical retention deletion.
- **Monitoring:** optional blackbox/Prometheus/alert templates parse; no live log/error sink, promtool/blackbox execution, alert receiver or outage drill. Use structured stdout/request IDs and no private data/bodies/tokens in sink/labels. YAML is not a deployed monitor.
- Bounded scan of **69 final static JS files**: no private-key, literal Supabase secret or credential-bearing PG/Redis URL pattern hit. Not comprehensive secret/dependency/penetration certification. Filled env/key/dump/log files are excluded from Docker context and must live outside Git.

## 6. Final tests: passed, failed, not run, blocked

### Passed

| Command/gate                                                                                    | Exact result                                                                                                                           |
| ----------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Complete backend, TZ=UTC, real PG + tools enabled                                               | **390 passed**, one Starlette/httpx deprecation warning, **54.99s**                                                                    |
| Complete backend, TZ=Asia/Kolkata, same guards/tools                                            | **390 passed**, same warning, **86.45s**                                                                                               |
| Real database scope within each suite                                                           | **19 migrated-schema cases + one actual backup/restore case**, plus four existing model-schema PG races; not SQLite concurrency claims |
| New staging safety tests within each suite                                                      | Six entrypoint fail-closed/template cases                                                                                              |
| Frontend API/Auth/BFF/security                                                                  | **84 passed**, zero failed/skipped                                                                                                     |
| TypeScript / ESLint / frontend Prettier                                                         | PASS, exit0 each                                                                                                                       |
| Production Next16.4.6 build                                                                     | PASS, exit0; final browser runs use restarted production artifact                                                                      |
| Ruff lint whole backend                                                                         | PASS                                                                                                                                   |
| Ruff format three touched/new backend test files                                                | PASS                                                                                                                                   |
| Python compileall backend app/migrations/tests                                                  | PASS                                                                                                                                   |
| Staging health Python lint/format/compilation + shell syntax                                    | PASS                                                                                                                                   |
| Four YAML files, Docker CMD/ENTRYPOINT JSON, no published ports, separate migration/runtime env | PASS static checks only                                                                                                                |
| Backend/frontend blank staging templates                                                        | Expected fail-closed **exit2**, fixed codes; no configured/provider-positive claim                                                     |
| Browser UTC/Asia-Kolkata final reruns                                                           | UTC: **244 passed (2.8m)**; Asia/Kolkata: **244 passed (2.7m)**                                                                        |

### Failed / investigated

- Whole-backend `ruff format --check .`: **71 files would be reformatted, 84 already formatted**. All71 offenders are byte-identical to the initial inventory. No unrelated formatting rewrite performed.
- First browser UTC run: **243 passed, one failed, 3.0m**. Global saved-name locator matched sidebar, overview tile and profile definition; inherited test/component source was unchanged before the failure. Corrected selector to semantic Profile summary region for name/email, keeping all assertions. First India run did not execute because the command chain stopped. Final full reruns are reported separately, not silently substituted for the initial result.
- Transient database setup/deparser comparison issues described above; final full backend/restore checks pass. No failing security assertion was removed to get green.

### Not run / blocked

Actual hosted customer/technician/admin HTTPS smoke, Supabase/mail/JWKS/provider compatibility, hosted Redis/CA/edge multi-instance outage, real object store/scanner/maps, monitoring/alert delivery, hosted encrypted backup/PITR/representative restore/permissions, image build/boot/registry/container/pinned-artifact tests and manual real-device/screen-reader review. Missing approved infrastructure/access/configuration and limited outbound network are disclosed blockers, not passes.

## 7. Performance

No product/client/Motion/font/image code changed. Investigated the same high-impact evidence rather than repeating Phase20's rejected visual/opacity experiments: hero text is LCP, client hydration/animation render delay, ~53KiB unused JS, ~70KB local variable font and highly variable main-thread blocking. Disconnected catalog/BFF still returns503 because no backend origin/Auth stack is configured; fallback remains labelled, not replaced with fake production data. A connected approved backend/edge is the first configuration gate; no provider call/secret is fabricated to hide console failures.

Production Next start, Lighthouse13.6.0, Chromium158, same URL/presets/flags, three serial runs per mobile/desktop before and after the same-code rebuild. Heavy backend/browser suites are not run concurrently with Lighthouse. Shared sandbox scheduling remains uncontrolled; results are lab samples, not causal performance or field INP evidence. Actual current before scores: mobile84/64/64 (**median64**), desktop71/74/73 (**median73**). Phase20's73/71 medians are historical, not controlled same-session before values. No 90+ or improvement claim.

| Pass   | Preset/run | Performance | FCP ms | LCP ms | TBT ms | CLS   | Speed index ms |
| ------ | ---------- | ----------- | ------ | ------ | ------ | ----- | -------------- |
| before | mobile 1   | 84          | 959.3  | 3326.9 | 349.0  | 0     | 1342.1         |
| before | mobile 2   | 64          | 962.2  | 3341.8 | 2252.5 | 0     | 1347.9         |
| before | mobile 3   | 64          | 946.6  | 3299.8 | 2318.5 | 0     | 1193.7         |
| before | desktop 1  | 71          | 271.1  | 737.6  | 942.0  | 0.002 | 726.7          |
| before | desktop 2  | 74          | 263.5  | 730.7  | 706.5  | 0.002 | 762.6          |
| before | desktop 3  | 73          | 254.7  | 751.0  | 718.5  | 0.002 | 776.4          |
| final  | mobile 1   | 87          | 916.8  | 3279.2 | 266.6  | 0     | 1251.6         |
| final  | mobile 2   | 75          | 987.8  | 3388.7 | 693.0  | 0     | 1410.3         |
| final  | mobile 3   | 79          | 963.3  | 3308.0 | 523.3  | 0     | 1322.4         |
| final  | desktop 1  | 73          | 257.2  | 744.8  | 741.5  | 0.002 | 945.8          |
| final  | desktop 2  | 71          | 268.0  | 740.9  | 1074.5 | 0.002 | 781.2          |
| final  | desktop 3  | 74          | 276.7  | 750.0  | 695    | 0.002 | 749.1          |

**Actual medians: mobile 64 → 79; desktop 73 → 73.** All runs: accessibility100, best-practices96, SEO100. The repeated scores remain below target; variation is disclosed, not a performance optimization claim. Product JS is unchanged (homepage script content-hash filenames match); native production rebuild/test-only selector changes do not establish causal improvement/regression. Idle PostgreSQL background checkpoints/shared-host resources can still vary. All12 audits report the same catalog503 fallback error, not a successfully connected staging API.

## 8. Exact executed commands / evidence

Local evidence under `/tmp/phase21` is intentionally not committed and may not persist into a later sandbox. This report and the four supporting documents preserve outcomes/instructions; binaries/dumps/traces are not repository artifacts.

### Safety and migrations

```sh
git branch --show-current
git rev-parse HEAD
git status --porcelain=v1 --untracked-files=all
git diff --cached --name-only
git diff -- backend/migrations/versions/0007_operations.py
# Read the already-present 0018 and compatibility/report; no migration edited.
cd backend
export FIXNEAR_TEST_POSTGRES_URL='postgresql+psycopg://fixnear_test@/fixnear_test_phase21?host=/tmp/phase21-pg-socket&port=55434'
ALEMBIC_DATABASE_URL="$FIXNEAR_TEST_POSTGRES_URL" /tmp/fixnear-venv/bin/alembic upgrade head
ALEMBIC_DATABASE_URL="$FIXNEAR_TEST_POSTGRES_URL" /tmp/fixnear-venv/bin/alembic current
/tmp/fixnear-venv/bin/alembic history
/tmp/fixnear-venv/bin/alembic heads
```

History was executed with the same ALEMBIC_DATABASE_URL exported in that shell. Logs `migration-fresh.log`, `alembic-{current,history,heads}.log`, `database-settings.log`. Private target URL in these instructions is a deliberately disposable socket fixture, never a production credential.

### Full backend including real backup

```sh
# backend/
export FIXNEAR_TEST_PG_BIN=/tmp/phase21/pg-tools/bin
export LD_LIBRARY_PATH=/tmp/phase21/pg-tools/lib
TZ=UTC FIXNEAR_BACKUP_EVIDENCE_PATH=/tmp/phase21/backup-utc.json /tmp/fixnear-venv/bin/python -m pytest -q
TZ=Asia/Kolkata FIXNEAR_BACKUP_EVIDENCE_PATH=/tmp/phase21/backup-india.json /tmp/fixnear-venv/bin/python -m pytest -q
/tmp/fixnear-venv/bin/ruff check .
/tmp/fixnear-venv/bin/ruff format --check .
/tmp/fixnear-venv/bin/ruff format --check tests/test_postgresql_backup_restore.py tests/test_postgresql_migrations.py tests/test_staging_preparation.py
/tmp/fixnear-venv/bin/python -m compileall -q app migrations tests
```

The full backend process also exports FIXNEAR_TEST_POSTGRES_URL above; absent DB/tools would explicitly skip real tests and could not establish success. Child dump/restore commands and scope guard details are in BACKUP_RESTORE_VERIFICATION.md. Test logs `backend-{utc,india}.log`, `ruff.log`, `ruff-format-{full,changed}.log`, `compile.log`, backup evidence JSONs.

### Frontend / final production browser

```sh
# frontend/
npm run test:api
npm run typecheck
npm run lint
npm run format:check
FIXNEAR_ALLOWED_HOSTS='localhost:3000,127.0.0.1:3000,3000-i89vvmwhz3m91hjw2fajd.e2b.app' npm run build
FIXNEAR_ALLOWED_HOSTS='localhost:3000,127.0.0.1:3000,3000-i89vvmwhz3m91hjw2fajd.e2b.app' npm run start -- --port 3000
export LD_LIBRARY_PATH=/tmp/al2023/lib
export PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium
export PLAYWRIGHT_CHROMIUM_ARGS='--no-sandbox --disable-dev-shm-usage --use-gl=angle --use-angle=swiftshader'
TZ=UTC PLAYWRIGHT_TIMEZONE_ID=UTC npm run test:e2e -- --workers=2
TZ=Asia/Kolkata PLAYWRIGHT_TIMEZONE_ID=Asia/Kolkata npm run test:e2e -- --workers=2
```

Logs `frontend-api.log`, `typecheck.log`, `lint.log`, `frontend-format.log`, `build.log`, `browser-utc-first.log`, `browser-{utc,india}.log`. Existing route/provider fixtures cover functional/error/role/media/location/notification/quote/operations, responsive, keyboard, reduced-motion/no-JS and axe scenarios; mocks are not external staging smoke.

### Staging configuration checks

```sh
# root; no image build/up/deployment executed
for script in deploy/staging/*-entrypoint.sh; do sh -n "$script"; done
/tmp/fixnear-venv/bin/ruff check deploy/staging/backend-healthcheck.py
/tmp/fixnear-venv/bin/ruff format --check deploy/staging/backend-healthcheck.py
/tmp/fixnear-venv/bin/python -m py_compile deploy/staging/backend-healthcheck.py
```

PyYAML installed to temporary `/tmp/phase21/yaml-tools` only: parsed four YAMLs, checked no published ports, read-only/capability guards, distinct migration/runtime env and JSON CMD/ENTRYPOINT arrays. Logs `staging-static-validation.log`, `staging-{ruff,format}.log`. Shell and health syntax are native checks, not image acceptance. Loaded each blank .env.example into a child validation process: backend `python -m app.core.production`, frontend `node production-config.mjs`, both expected exit2 (`*-template-rejection.log`). No filled template or fake production value was used. Provider-positive shape fixtures, where present in existing unit tests, remain synthetic only.

### Lighthouse runner

```sh
# root; same command for pass=before and pass=final; before files omit the pass suffix
export LD_LIBRARY_PATH=/tmp/al2023/lib CHROME_PATH=/tmp/chromium
for mode in mobile desktop; do
 for run in 1 2 3; do
  extra=''; if [ "$mode" = desktop ]; then extra='--preset=desktop'; fi
  /tmp/phase18-tools/node_modules/.bin/lighthouse http://127.0.0.1:3000/ $extra \
    --only-categories=performance,accessibility,best-practices,seo \
    --chrome-flags='--headless --no-sandbox --disable-dev-shm-usage --use-gl=angle --use-angle=swiftshader' \
    --output=json --output-path="/tmp/phase21/lighthouse-$pass-$mode-$run.json" --quiet
 done
done
```

Before runner used `lighthouse-$mode-$run.json`; final runner uses `lighthouse-final-$mode-$run.json`. All logs/JSON are temporary; report retains actual numeric outcomes, not estimates.

## 9. What remains, in execution order

1. Accountable operator explicitly authorizes isolated hosting/project/domain/network/secret-manager target. Inject approved non-production Auth/DB/Redis/CA values privately; authorize audited test-admin setup. No credentials in chat/code.
2. Review/pin/scan immutable dependency/base-image artifact, actually build/boot prepared containers; verify read-only/cache/CA/runtime/migration role separation and actual HTTPS/private ingress/proxy behavior. Docker templates alone do not close this. Review database-provider logs separately: SQL/constraint details can contain row contents even when application logs are redacted; local tests contain synthetic data only.
3. Rehearse actual hosted fresh/previous migrations and representative isolated encrypted restore/PITR/grants; record verified recovery objectives and retention/deletion owner.
4. Run real Supabase code-template/signup/session/refresh/logout/recovery/role/suspension/provider-failure tests on HTTPS. No callback/PKCE support unless separately required and reviewed. Verify Redis shared/edge limits and outage/recovery.
5. Connect real log/probe/alert sink and receiver, test incident/recovery. Execute full synthetic customer/technician/admin staging matrix and negative ownership checks. Keep uploads/scanner/external notifications/maps outside scope until individually approved/tested.
6. Before any pilot: appropriate **adult + qualified business/legal/accounting/privacy/safety oversight**, actual vetted providers/limited Pune coverage/capacity/support/terms/complaints/warranties and explicit rollout approval. Six categories only. Managed/Connect responsibilities and genuine offline payee/invoice route must be separate and disclosed. **Phase13 remains parked**: no capture/refund/commission/payout/settlement/ledger execution, no automatic real onboarding/home visits.
7. Repeat connected production performance under controlled target conditions; current TBT/LCP/API issues and security/artifact/manual accessibility residuals remain open. Do not trade access/functionality for a score.

Detailed synthetic journey/approval matrix: **docs/MVP_RELEASE_CHECKLIST.md**. No operational/provider approval is implied by documentation. The local restore gap is closed; hosted backup readiness and genuinely usable staging are not.

**Final status: PARTIALLY COMPLETE. Release decision: A. NOT READY FOR STAGING.**

## 10. Final preservation / file inventory

**Final delta: 2 existing test files changed; 20 new files.** Of 430 initially hashed files, **428 are byte-identical**, with only the two listed test changes. No original file is missing. All 18 numbered migration files, all parked Phase13 and Phase14 product files are unchanged. Final full Git status **215 entries**, staged **0**; branch/HEAD unchanged. The 20 new files plus one previously clean test status explain the increase from 194; inherited dirty work is not counted as Phase21 edits.

| Existing file                                 | Change                                                    |
| --------------------------------------------- | --------------------------------------------------------- |
| `backend/tests/test_postgresql_migrations.py` | Already-applied0007 data-preserving upgrade case.         |
| `frontend/e2e/dashboard.spec.ts`              | Semantic saved-profile locator fix, no removed assertion. |

| New file                                          | Purpose                                                                           |
| ------------------------------------------------- | --------------------------------------------------------------------------------- |
| `.dockerignore`                                   | Keep environment/auth/key/dump/log/Git/build artifacts out of image context.      |
| `PHASE21_FINAL_REPORT.md`                         | Actual changes/results, blockers/connectivity, release decision and preservation. |
| `backend/tests/test_postgresql_backup_restore.py` | Real guarded pg_dump/pg_restore/data/schema/restored-app regression.              |
| `backend/tests/test_staging_preparation.py`       | Six fail-closed entrypoint/blank-template safety cases.                           |
| `deploy/staging/backend-entrypoint.sh`            | Mandatory secret-safe backend production shape gate before exec.                  |
| `deploy/staging/backend-healthcheck.py`           | Private coarse readiness probe with valid Host, no sensitive output.              |
| `deploy/staging/backend.Dockerfile`               | Nonroot native backend artifact/start preparation; not engine-tested.             |
| `deploy/staging/backend.env.example`              | Blank-provider runtime template, production safety and disabled media.            |
| `deploy/staging/blackbox.example.yaml`            | TLS-verifying external HTTP probe module template, not deployed.                  |
| `deploy/staging/compose.yaml`                     | Isolated no-public-port stack/migration profile/CA/security preparation.          |
| `deploy/staging/fixnear-alerts.example.yaml`      | Failed/missing-probe alert rules, no receiver/deployment claimed.                 |
| `deploy/staging/frontend-entrypoint.sh`           | Mandatory full frontend shape gate before serving.                                |
| `deploy/staging/frontend.Dockerfile`              | Nonroot production Next build/start preparation; no secret build args.            |
| `deploy/staging/frontend.env.example`             | Blank Auth/API runtime template; maps/proxy trust off.                            |
| `deploy/staging/operator.env.example`             | Private-file/CA paths and nonsensitive artifact/host interpolation only.          |
| `deploy/staging/prometheus.example.yaml`          | Private blackbox scrape/target template; no monitoring connection.                |
| `docs/BACKUP_RESTORE_VERIFICATION.md`             | Actual local restore evidence, limitations and proposed hosted procedure.         |
| `docs/MVP_RELEASE_CHECKLIST.md`                   | Synthetic full-role HTTPS matrix, six-category Pune scope, approval gates.        |
| `docs/PRODUCTION_ENVIRONMENT_SETUP.md`            | Per-service inventory, missing config, exact Auth/setup and privacy scope.        |
| `docs/STAGING_DEPLOYMENT_GUIDE.md`                | Future authorized build/start/migration/ingress/rollback instructions.            |

Final evidence inventory: `/tmp/phase21/preservation.json`; temporary logs/status/tool binaries/dumps remain outside Git. No deployment or real onboarding/provider/payment operation occurred.

### Initial full status (recorded before Phase21 edits)

```text
 M .env.example
 M .gitignore
 M README.md
 M backend/app/api/v1/__init__.py
 M backend/app/api/v1/health.py
 M backend/app/api/v1/support.py
 M backend/app/core/config.py
 M backend/app/core/errors.py
 M backend/app/core/logging_config.py
 M backend/app/db/session.py
 M backend/app/main.py
 M backend/app/models/__init__.py
 M backend/app/models/booking_management.py
 M backend/app/models/homepassport.py
 M backend/app/models/notifications.py
 M backend/app/models/technician_management.py
 M backend/app/schemas/booking_management.py
 M backend/app/schemas/homepassport.py
 M backend/app/schemas/operations.py
 M backend/app/schemas/technician_management.py
 M backend/app/services/booking_management.py
 M backend/app/services/booking_storage.py
 M backend/app/services/document_storage.py
 M backend/app/services/homepassport.py
 M backend/app/services/notification_delivery.py
 M backend/app/services/notifications.py
 M backend/app/services/operations_audit.py
 M backend/app/services/support.py
 M backend/app/services/technician_discovery.py
 M backend/app/services/technician_management.py
 M backend/app/workers/notification_delivery.py
 M backend/migrations/README.md
 M backend/migrations/versions/0007_operations.py
 M backend/requirements.txt
 M backend/tests/test_booking_management.py
 M backend/tests/test_database_migrations.py
 M backend/tests/test_homepassport.py
 M backend/tests/test_operations.py
 M frontend/.env.example
 M frontend/app/admin/notification-deliveries/page.tsx
 M frontend/app/api/backend/[...path]/route.ts
 M frontend/app/globals.css
 M frontend/app/layout.tsx
 M frontend/app/login/page.tsx
 M frontend/app/page.tsx
 M frontend/components/animation/CustomCursor.tsx
 M frontend/components/layout/Footer.tsx
 M frontend/components/navigation/Navbar.tsx
 M frontend/components/shared/Brand.tsx
 M frontend/components/shared/Reveal.tsx
 M frontend/components/shared/SectionHeading.tsx
 M frontend/components/ui/Button.tsx
 M frontend/components/ui/ComingSoonButton.tsx
 M frontend/e2e/homepage.spec.ts
 M frontend/e2e/location-discovery.spec.ts
 M frontend/e2e/phase8-bookings.spec.ts
 M frontend/features/admin/components/AdminAuditPage.tsx
 M frontend/features/admin/components/AdminCustomersPage.tsx
 M frontend/features/admin/components/AdminOverviewPage.tsx
 M frontend/features/admin/components/AdminReviewsPage.tsx
 M frontend/features/admin/components/AdminServiceCatalogPage.tsx
 M frontend/features/admin/components/AdminShell.tsx
 M frontend/features/admin/components/AdminTechnicianReviewPage.tsx
 M frontend/features/auth/components/RecoveryForm.tsx
 M frontend/features/auth/components/SignupForm.tsx
 M frontend/features/auth/components/VerifyEmailForm.tsx
 M frontend/features/bookings/components/AdminBookingDetailPage.tsx
 M frontend/features/bookings/components/AdminBookingListPage.tsx
 M frontend/features/bookings/components/BookingFrame.tsx
 M frontend/features/bookings/components/CustomerBookingCreatePage.tsx
 M frontend/features/bookings/components/CustomerBookingDetailPage.tsx
 M frontend/features/bookings/components/CustomerBookingListPage.tsx
 M frontend/features/bookings/components/TechnicianBookingDetailPage.tsx
 M frontend/features/bookings/components/TechnicianBookingListPage.tsx
 M frontend/features/bookings/components/TechnicianBookingNotice.tsx
 M frontend/features/bookings/components/booking-ui.tsx
 M frontend/features/dashboard/components/ActivityPageContent.tsx
 M frontend/features/dashboard/components/AddressesPageContent.tsx
 M frontend/features/dashboard/components/DashboardActionButton.tsx
 M frontend/features/dashboard/components/DashboardCard.tsx
 M frontend/features/dashboard/components/DashboardFields.tsx
 M frontend/features/dashboard/components/DashboardOverview.tsx
 M frontend/features/dashboard/components/DashboardPageHeader.tsx
 M frontend/features/dashboard/components/DashboardShell.tsx
 M frontend/features/dashboard/components/DemoActivityCard.tsx
 M frontend/features/home/FinalCtaSection.tsx
 M frontend/features/home/HeroVisual.tsx
 M frontend/features/home/HomePassportSection.tsx
 M frontend/features/home/HowItWorksSection.tsx
 M frontend/features/home/PriceLockSection.tsx
 M frontend/features/home/ServiceCategoryCard.tsx
 M frontend/features/home/ServiceExplorer.tsx
 M frontend/features/home/TechnicianSection.tsx
 M frontend/features/home/TrustSection.tsx
 M frontend/features/homepassport/components/AdminHomePassportPage.tsx
 M frontend/features/homepassport/components/ApplianceDetailPage.tsx
 M frontend/features/homepassport/components/ApplianceForm.tsx
 M frontend/features/homepassport/components/ClaimsPage.tsx
 M frontend/features/homepassport/components/DocumentsPage.tsx
 M frontend/features/homepassport/components/HomePassportPageContent.tsx
 M frontend/features/homepassport/components/WarrantiesPageContent.tsx
 M frontend/features/homepassport/components/WarrantyDetailPage.tsx
 M frontend/features/homepassport/components/passport-ui.tsx
 M frontend/features/notifications/components/NotificationCenter.tsx
 M frontend/features/reviews/components/CustomerReviewsPage.tsx
 M frontend/features/reviews/components/TechnicianReviewsPage.tsx
 M frontend/features/services/components/NearbyTechnicianDiscovery.tsx
 M frontend/features/services/components/PublicTechnicianServiceProfilePage.tsx
 M frontend/features/services/components/ServiceAreaMap.tsx
 M frontend/features/services/components/ServiceCard.tsx
 M frontend/features/services/components/ServiceCatalog.tsx
 M frontend/features/services/components/ServiceDetailLoader.tsx
 M frontend/features/services/components/ServiceDetailPage.tsx
 M frontend/features/services/components/ServiceFaq.tsx
 M frontend/features/services/components/ServiceIllustration.tsx
 M frontend/features/services/components/ServiceProblems.tsx
 M frontend/features/support/components/AdminSupportDeskPage.tsx
 M frontend/features/support/components/CustomerSupportPage.tsx
 M frontend/features/technician/components/TechnicianApiManagementPage.tsx
 M frontend/features/technician/components/TechnicianApiNotice.tsx
 M frontend/features/technician/components/TechnicianAvailabilityPage.tsx
 M frontend/features/technician/components/TechnicianCoveragePage.tsx
 M frontend/features/technician/components/TechnicianDashboardShell.tsx
 M frontend/features/technician/components/TechnicianEarningsPage.tsx
 M frontend/features/technician/components/TechnicianFields.tsx
 M frontend/features/technician/components/TechnicianJobsPage.tsx
 M frontend/features/technician/components/TechnicianOverview.tsx
 M frontend/features/technician/components/TechnicianServicesPage.tsx
 M frontend/features/technician/components/TechnicianVerificationPage.tsx
 M frontend/lib/api/client.ts
 M frontend/lib/api/homepassport.ts
 M frontend/lib/api/support.ts
 M frontend/lib/api/technician-management.ts
 M frontend/package-lock.json
 M frontend/package.json
 M frontend/playwright.config.ts
 M frontend/tests/backend-api.test.mjs
?? PHASE16_FINAL_REPORT.md
?? PHASE17_FINAL_REPORT.md
?? PHASE18_FINAL_REPORT.md
?? PHASE19_FINAL_REPORT.md
?? PHASE20_FINAL_REPORT.md
?? backend/app/api/v1/marketplace.py
?? backend/app/api/v1/media.py
?? backend/app/core/observability.py
?? backend/app/core/production.py
?? backend/app/models/marketplace.py
?? backend/app/models/media.py
?? backend/app/services/marketplace.py
?? backend/app/services/marketplace_notifications.py
?? backend/app/services/media_providers.py
?? backend/app/services/media_validation.py
?? backend/app/services/private_media.py
?? backend/migrations/versions/0016_private_media.py
?? backend/migrations/versions/0017_marketplace_operations.py
?? backend/migrations/versions/0018_operations_boolean_default.py
?? backend/tests/test_booking_media.py
?? backend/tests/test_marketplace.py
?? backend/tests/test_postgresql_migrations.py
?? backend/tests/test_postgresql_readiness.py
?? backend/tests/test_private_media.py
?? backend/tests/test_production_readiness.py
?? backend/tests/test_timezone_boundaries.py
?? docs/DATABASE_BACKUP_AND_RECOVERY.md
?? docs/DESIGN_SYSTEM.md
?? docs/MIGRATION_COMPATIBILITY.md
?? docs/POSTGRESQL_VERIFICATION.md
?? docs/PRIVATE_MEDIA.md
?? docs/PRODUCTION_BLOCKERS.md
?? docs/PRODUCTION_CONFIGURATION_VALIDATION.md
?? docs/PRODUCTION_DEPLOYMENT.md
?? docs/PRODUCTION_SECURITY_CHECKLIST.md
?? docs/PUNE_PILOT_CHECKLIST.md
?? docs/RELEASE_BLOCKER_REGISTER.md
?? frontend/app/admin/operations/page.tsx
?? frontend/components/navigation/useDrawerFocus.ts
?? frontend/components/shared/PageEntrance.tsx
?? frontend/components/ui/Badge.tsx
?? frontend/components/ui/Dialog.tsx
?? frontend/components/ui/Feedback.tsx
?? frontend/components/ui/Toast.tsx
?? frontend/components/ui/Tooltip.tsx
?? frontend/components/ui/styles.ts
?? frontend/e2e/phase16-media.spec.ts
?? frontend/e2e/phase17-marketplace.spec.ts
?? frontend/e2e/phase18-design.spec.ts
?? frontend/e2e/phase19-readiness.spec.ts
?? frontend/features/admin/components/MarketplaceOperationsPage.tsx
?? frontend/features/bookings/components/BookingMedia.tsx
?? frontend/features/bookings/components/BookingOperationsTools.tsx
?? frontend/features/home/FaqSection.tsx
?? frontend/lib/api/media.ts
?? frontend/production-config.mjs
?? frontend/tests/production-config.test.mjs
```
