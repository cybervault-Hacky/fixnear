# FixNear Phase 13 — Live Location, Maps, Navigation & Arrival ETA

Date: 2026-12-02 UTC. Repository: `cybervault-Hacky/fixnear`. Branch: `arena/d7c2af62-fixnear`. HEAD remains `c851a028e9494d48c60a2db042f7a7f58f5e484f`.

## Decision

**PARTIALLY IMPLEMENTED. NOT COMPLETED.** Local location-lifecycle hardening and tests are delivered, but routing-derived ETA, external-map acceptance, account-wide online/offline presence, and complete guarded real-stack regression remain outstanding. The report filename is the requested reporting location, not a completion declaration.

Phase 12's prior completion report and evidence are preserved unchanged. **Phase 6 remains PARTIALLY COMPLETED. Phase 14 was not started.** No `.env`, `.env.local`, live-provider credentials, commits, pushes or deployments were created.

## Inspection and reuse

Before editing: inspected branch/HEAD/status, read `docs/PHASE12_FINAL_VERIFICATION.md`, inspected existing booking location API/model, customer address capture, assignment/terminal transitions, private booking projections, notifications, technician controls, browser geolocation helper, service-area Leaflet/MapTiler integration, CSP and prior location tests. Saved the starting diff/status and documentation snapshot under `/tmp/fixnear-phase13`.

Reused the existing `booking_location_sharing` row, assignment checks/booking-first lock order, explicit one-shot browser GPS, manual address fallback, operations audit, booking detail views, Leaflet and the existing optional `NEXT_PUBLIC_MAPTILER_KEY` configuration. No duplicate tracking table, new migration, unrelated provider, synthetic route, route-distance calculation or ETA countdown was added. Existing manual visit estimates remain explicitly manual and separate from arrival routing.

## Delivered changes

- Device capture timestamp is forwarded by the current browser helper. When supplied, the backend rejects fixes older than 60 seconds, more than 10 seconds in the future, or not newer than the last accepted fix. Invalid/non-finite coordinates remain rejected by validated schemas.
- Only the latest technician fix is stored, rounded to four decimal places (approximately 11 metres latitude precision); reported accuracy is not represented as better than 11 metres. No location trail/history is collected.
- Sharing becomes stopped and coordinates clear when its booking/version/technician no longer matches or it has been idle for 15 minutes. Stale fixes remain hidden after five minutes under the existing projection rule.
- Cancellation/completion through the existing status engine clear coordinates immediately. Phase 12's reassignment clearing of previous ETA/consent remains intact.
- Added bounded one-shot retention worker `python -m app.workers.location_retention`. It selects invalid/expired rows, locks booking before sharing, and clears records without logging coordinates. It requires an operator-scheduled invocation for unattended cleanup; no scheduler was deployed.
- Browser sharing remains a separate explicit consent action followed by a separate foreground GPS tap. No watchPosition/background tracking was introduced. An in-flight GPS response is not submitted if the page became hidden or the component's booking changed.
- Visible-page status refresh runs every 30 seconds to re-check authorization/freshness. Request generations prevent older reads from overwriting newer consent actions; polling does not run mutations or collect GPS and is paused during mutations.
- Added private booking map component using the existing Leaflet/MapTiler integration. It accepts only authorized booking coordinates/fresh technician projections. It makes no tile requests before explicit map-loading consent, explains third-party viewed-area exposure, provides a close control, and reports missing configuration/tile failures without a fabricated map.
- Customer and accepted technician detail views pass only their already-authorized customer coordinates to the private map. Address text and location text remain usable when maps are absent.
- Added admin aggregate location-health endpoint (no coordinates), booking-specific reason-required stop/clear endpoint, and admin detail controls. Sensitive admin reads retain audit; stop actions record actor/reason/entity/time. Existing role authorization remains unchanged.
- UI explicitly says route distance and arrival ETA are unavailable without verified routing. Sharing consent is not represented as technician online availability or confirmed travel.

## Requirement classifications

`VERIFIED` is limited to the executed scope described, not an assertion of external-provider or physical GPS accuracy. `IMPLEMENTED` means code exists but the stated acceptance is incomplete. No outstanding row is waived.

| Requirement | Classification | Evidence / remaining limitation |
|---|---|---|
| Explicit customer GPS permission | VERIFIED locally | Existing helper called only by explicit gesture; existing browser permission tests pass. No real-device GPS accuracy acceptance claimed. |
| Manual address fallback on GPS denial/unavailability | VERIFIED locally | Four existing discovery tests and new denial UI checks pass; existing customer address form remains manual-first. |
| Exact customer address private before accepted assignment | VERIFIED locally | Full backend privacy suites pass; new real BFF case verifies pre-acceptance address is null and sharing is denied. |
| No unnecessary coordinates to other customers/technicians | VERIFIED at backend/local API level | Existing scoped assignment/owner checks retained; real stranger read gets 404; full backend authorization regression passes. Full guarded browser repeat still outstanding. |
| Clear consent/privacy explanation | VERIFIED locally | New sharing/map explanations, permission denial and four-width UI checks. |
| Sharing only on valid accepted assignment and explicit consent | VERIFIED locally | Real BFF pre-acceptance enable denied, enable accepted only after assignment acceptance; backend invalidation/ownership tests. |
| Technician account-wide online/offline controls | UNVERIFIED / not implemented in this increment | Booking-scoped enable/pause/stop exists; no global presence state is inferred or fabricated. A genuine online/offline lifecycle still needs design/implementation and acceptance. |
| Booking-scoped location-sharing controls | VERIFIED locally | Existing controls retained; explicit GPS tap, pause and stop browser regression; admin stop real-stack case. |
| Backend location ownership/assignment checks | VERIFIED locally | Full backend suite and real owner/stranger/admin tests. |
| Stale/invalid/replayed update rejection | IMPLEMENTED; partially VERIFIED | Supplied timestamp age/future/order checks and numeric validation pass new tests. `captured_at` remains optional for backward compatibility: legacy callers are stamped at receipt time. Requiring device capture time for every supported client is an unresolved acceptance decision. No claim that arbitrary clients can prove physical GPS provenance. |
| Precision minimization | VERIFIED locally | Four-decimal rounding and minimum reported precision asserted in backend and real BFF tests. |
| Minimized retention and expiry | IMPLEMENTED; partially VERIFIED | Idle expiry/read cleanup and bounded worker tested; terminal cleanup immediate. Worker scheduling/operational deployment is not configured, so unattended physical purge is not claimed. |
| Stop after reassignment/cancellation/completion | VERIFIED at backend level | Full prior reassignment/privacy tests pass; terminal clear tests plus real cancellation denial; complete Phase 12 guarded browser rerun remains outstanding. |
| No unsupported background tracking | VERIFIED locally | No watchPosition loop/service worker added; denial test throws if watchPosition called, hidden-page check before sending, all GPS remains one-shot. |
| Reuse existing map provider | VERIFIED by inspection | Leaflet/MapTiler reused, existing CSP respected, no new map dependency. |
| Private authorized customer/technician markers | IMPLEMENTED | Only authorized props/fresh fixes feed private map. No configured live tile-provider/browser marker acceptance was possible. |
| Mobile-friendly private map interactions | IMPLEMENTED / UNVERIFIED with live tiles | Scroll-wheel zoom disabled, standard Leaflet touch controls, responsive region and text fallback. External loaded-map keyboard/touch/attribution acceptance remains unexecuted. |
| Real provider route information/navigation | BLOCKED | No routing integration/configuration. No live credentials requested or added; no fabricated route/distance or external navigation success claim. |
| Arrival ETA from actual fix and route duration | BLOCKED | No routing response. UI deliberately shows unavailable, not a straight-line/travel-speed guess. |
| Matching time distinct from arrival ETA | VERIFIED locally | No matching countdown reused; explicit unavailability text asserted by browser tests; existing manual estimates remain manual. |
| ETA refresh/staleness after reliable fixes | UNVERIFIED / BLOCKED on routing | Location freshness is refreshed; route-derived ETA has not been implemented or accepted. |
| Provider missing/failure handling | IMPLEMENTED; partially VERIFIED | Missing-provider text/no tile requests verified. Leaflet import/tile-error fallback implemented; no actual external failure-response acceptance executed. |
| Admin location-service health | VERIFIED locally for stored-state health | Admin-only counts/stale records/no coordinates; real admin control exercised. Not an external-provider uptime probe. |
| Audit sensitive admin reads/actions | VERIFIED locally | Existing read audit retained; new stop reason/actor/entity audited and tested. |
| Operational stale/failure controls | IMPLEMENTED; partially VERIFIED | Reasoned stop/clear control and bounded worker; no automatic deployed scheduler/provider-health integration. |
| Customer/technician/admin authorization | VERIFIED locally | New and existing backend plus real BFF 403/404 controls; no new public location read endpoint. |
| Accessibility/responsiveness 320/390/768/1440 | VERIFIED for new controls and fallback UI | Four full-page UI-contract axe/no-overflow cases; real-stack admin location section checked at all four widths. Loaded third-party map accessibility remains UNVERIFIED. |
| Complete backend/API/static/migration regression | VERIFIED | 530 backend/102 frontend API passes and gates below. No new migration; current head 0023 remains unchanged. |
| General browser regression | VERIFIED | 293 passes; 79 intentional real-harness guards. |
| Complete applicable guarded real-stack browser regression | UNVERIFIED | Only the new Phase 13 real-local case was executed here. Prior Phase 4–12 TLS/real-stack guarded profiles have not been rerun under Phase 13. Phase 12 historical evidence is not substituted. |

## Executed verification

| Gate | Result |
|---|---|
| Full backend with disposable PostgreSQL, migrations, backup/restore binaries | **530 passed, 0 skipped**, one existing Starlette/httpx TestClient deprecation warning |
| New Phase 13 backend cases | **5 passed**, included above |
| Full frontend API/BFF/helper suite | **102 passed**, 0 failed/skipped |
| Full general browser invocation | **293 passed, 79 guarded skips**, 0 failed |
| Final-source focused Phase 13 browser invocation | **5 passed**: one real browser/BFF/API/PostgreSQL case plus four isolated UI/permission/axe cases |
| Existing location discovery browser suite | **4 passed** |
| TypeScript, ESLint, production build | Passed |
| Ruff, Python compilation, pip consistency, whitespace | Passed |
| npm audit / npm audit --omit=dev | 0 vulnerabilities / 0 vulnerabilities |
| Fresh disposable database migration | Upgrade to existing `0023_technician_jobs` passed; full backend migration/metadata/backup suites passed |

The generic suite's 293 includes the four new UI cases and the four existing discovery cases. These are not added again to claim a unique count. The new real Phase 13 case passed separately. **No claim of full current browser-inventory coverage is made.**

### Real-stack boundaries

The new real test uses the standard **development HTTP loopback origin**, actual Next.js BFF, actual FastAPI JWT verification and a migrated disposable PostgreSQL database. Production TLS settings/tests were not weakened; `ignoreHTTPSErrors:false` remains in the new context. This does **not** replace production-origin strict-TLS acceptance. Offline harness seeds only identities/eligibility; actual bookings/assignment/consent/update/stop/cancel happen through the browser's relative BFF endpoints.

Coordinates sent in tests are explicit isolated validation inputs, not a claim of observed physical GPS. GPS-denial UI fixtures are test-only. No map/routing service response was mocked into production functionality.

## Exact commands

Working directory `/home/user/fixnear`, except commands under the frontend heading.

Environment bootstrap (prior turn's ignored environments and `/tmp` harness were absent in this sandbox):

```sh
python -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
.venv/bin/pip install pgserver
```

Disposable PostgreSQL setup used `pgserver.get_server('/tmp/fixnear-pg-phase13', cleanup_mode=None)` and `server.psql('CREATE DATABASE fixnear_test_phase13')`; a separate `fixnear_test_phase13_browser` was created the same way. No production database was used.

```sh
FIXNEAR_TEST_POSTGRES_URL='postgresql+psycopg://postgres@/fixnear_test_phase13?host=/tmp/fixnear-pg-phase13' \
FIXNEAR_TEST_PG_BIN=/home/user/fixnear/.venv/lib/python3.11/site-packages/pgserver/pginstall/bin \
.venv/bin/pytest backend/tests -q
.venv/bin/pytest backend/tests/test_phase13_location.py -q
.venv/bin/pytest backend/tests/test_booking_location_sharing.py backend/tests/test_phase12_technician_jobs.py -q
.venv/bin/ruff check backend
.venv/bin/python -m compileall -q backend/app backend/migrations backend/tests
.venv/bin/pip check
git diff --check
cd backend
ALEMBIC_DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase13_browser?host=/tmp/fixnear-pg-phase13' ../.venv/bin/alembic upgrade head
```

Frontend commands:

```sh
cd frontend
npm ci
npm run typecheck
npm run lint
npm run test:api
FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000 npm run build
npm audit
npm audit --omit=dev
```

Browser binary was installed **outside the repository dependency graph**:

```sh
npm install --prefix /tmp/fixnear-phase13/browser @sparticuz/chromium
```

Its ESM `build/index.js` `executablePath()` extracted `/tmp/chromium`. The package's `bin/al2023.tar.br` was Brotli-decompressed with Node and extracted to `/tmp/fixnear-phase13/browser-libs` for missing NSS/NSPR libraries. No certificate-check bypass was used.

Real-local server launch at repository root:

```sh
APP_ENV=test LOG_LEVEL=WARNING FIXNEAR_PHASE6_ISOLATED=1 \
FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase13/tokens.json \
DATABASE_URL='postgresql+psycopg://postgres@/fixnear_test_phase13_browser?host=/tmp/fixnear-pg-phase13' \
FRONTEND_URL=http://127.0.0.1:3000 PYTHONPATH=backend \
.venv/bin/uvicorn tests.support.phase8_server:app --host 0.0.0.0 --port 8765 --log-level warning
```

Frontend server:

```sh
FIXNEAR_API_BASE_URL=http://127.0.0.1:8765 SUPABASE_URL=http://127.0.0.1:8765 \
SUPABASE_ANON_KEY=offline-local-harness npm run dev -- --port 3000
```

All browser commands below ran in `frontend/`:

```sh
LD_LIBRARY_PATH=/tmp/fixnear-phase13/browser-libs/lib \
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium PLAYWRIGHT_CHROMIUM_ARGS=--no-sandbox \
npx playwright test location-discovery --workers=1 --output=/tmp/fixnear-phase13/location-browser-results

LD_LIBRARY_PATH=/tmp/fixnear-phase13/browser-libs/lib \
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium PLAYWRIGHT_CHROMIUM_ARGS=--no-sandbox \
PLAYWRIGHT_JSON_OUTPUT_FILE=/tmp/fixnear-phase13/browser.json \
npx playwright test --workers=2 --reporter=list,json --output=/tmp/fixnear-phase13/browser-results

LD_LIBRARY_PATH=/tmp/fixnear-phase13/browser-libs/lib \
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium PLAYWRIGHT_CHROMIUM_ARGS=--no-sandbox \
FIXNEAR_E2E_PHASE13=1 FIXNEAR_PHASE13_TOKEN_FILE=/tmp/fixnear-phase13/tokens.json \
npx playwright test phase13-location phase8-bookings --grep 'Phase13' --workers=1 \
  --output=/tmp/fixnear-phase13/final-focused-results
```

The final production build and focused five-case browser run followed the final frontend mutation-generation safeguards. Full backend followed the last backend edit. Final TypeScript/ESLint/API and dependency gates also passed.

### Initial unsuccessful runs

- First command tried the preceding session's `.venv`, which was absent. Recreated dependencies without environment files.
- First backend run without disposable PostgreSQL: 496 passed/34 skipped. First configured run failed because the pgserver handle's default exit cleanup stopped the database after setup: 496 passed, 33 fixture errors and one backup failure. Restarted with explicit lifetime (`cleanup_mode=None`); final full run **530 passed/no skips**. No test guards/assertions were removed.
- First browser launch lacked NSS/NSPR libraries and all four discovery cases failed before navigation. Extracted the browser package's supporting libraries; discovery then passed 4/4. No TLS setting was disabled.
- The package has an ESM export, so an initial CommonJS directory require failed; importing its actual ESM entry extracted the executable successfully.

## Privacy review

- No GPS capture on page load, poll, consent enable or admin monitoring; only the separate technician/customer GPS gesture requests a fix. Polling reads authorized server state only.
- Browser positions are not stored in localStorage or URLs. Server stores a single scoped fix, not a movement trail; audit changed-fields metadata does not include coordinate values.
- Customer/technician exact coordinates only enter the private map after existing booking authorization and an additional third-party map-loading consent. Missing provider makes no map request. Map tiles can reveal a viewed area to MapTiler; that is explained before loading.
- No third-party navigation URL automatically receives an address. No external routing is called; no route length or arrival ETA is guessed.
- Prior technician access remains denied on reassignment; terminal status transitions physically clear existing coordinates. Lazy idle expiry and the bounded worker supplement visibility checks.
- Legacy timestamp-omitting callers and unscheduled physical-retention cleanup remain explicit limitations, not verified guarantees.
- Stored-state health contains no booking/customer/technician coordinates or identities. Detailed admin reads/stop actions remain role-restricted and audited.

## Evidence and preservation

`docs/phase13-evidence/` contains sanitized final command outputs: backend PostgreSQL, frontend API/static/build/audit, generic browser, focused UI/real-stack, location-discovery and migration logs. Raw traces, offline token files and browser JSON remain outside Git under `/tmp/fixnear-phase13`; they can contain ephemeral cookies/tokens and are not published.

`preserved-documents.json` records SHA-256 for **452** pre-existing documentation/evidence files, restored and checked byte-for-byte from the pre-Phase-13 snapshot. Generic regression overwrote 42 old generated evidence files; those originals were restored, not reset from Git. No Phase 1–12 report or migration was edited. Added tests retain prior assertions and existing tests; no new test-only behavior was put in production maps.

## Exact completion blockers / next Phase 13 work

1. Implement a truthful account-wide technician online/offline presence lifecycle; booking consent must remain a separate state and cannot imply availability.
2. Resolve mandatory capture-time behavior for legacy location clients; expand concurrent/out-of-order/expiry PostgreSQL and real-browser acceptance for the final contract.
3. Complete real tile-provider map loading/failure/touch/keyboard/accessibility acceptance. **BLOCKED** without a configured verified provider; no live credentials requested.
4. Implement/accept real routing/navigation and route-derived arrival ETA. **BLOCKED** without supported routing integration/provider responses. Explicit unavailability is the current safe behavior.
5. Configure and verify operational scheduling of bounded retention cleanup if unattended purge is part of deployment acceptance. No deployment was authorized.
6. Rerun all 79 guarded real-stack browser identities under their proper strict-TLS/provider-unconfigured profiles; the new development-origin test is not a substitute.
7. Repeat final all-role four-width accessibility with a configured real private map and any eventual routing/ETA/presence controls.

**Phase 13 remains PARTIALLY IMPLEMENTED.** Phase 12 stays completed on its prior evidence; Phase 6 stays partially completed; Phase 14 remains out of scope.
