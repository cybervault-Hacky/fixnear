# Phase 8 — booking and explainable matching verification

## Classification: VERIFIED — Phase 8 required local acceptance COMPLETE

All nine local completion requirements in the Phase 8 final-verification request now pass. This is **local acceptance completion only**, not production readiness, live-provider verification, or a physical Android claim. Phase 6 remains PARTIALLY COMPLETED. Live provider work remains owner-deferred/BLOCKED and no Phase 9 work was started.

The previous partial classification below was closed by a real local Chromium → trusted HTTPS gateway → Next.js BFF → FastAPI → migrated PostgreSQL walkthrough, without any route interception in the new acceptance suite. The initial implementation evidence is retained; the **completion run** and matrix immediately below are authoritative for current results.

No commit, push, deploy, branch switch, reset, stash or clean was performed. Work remains on `arena/7d337823-fixnear`, base/HEAD `691538b43f42a326912d4fde683275ba655e0269`. No root `.env` or `frontend/.env.local`, provider credentials or production fixtures were added.

## Final local acceptance matrix

Every requested outstanding requirement is classified separately. `VERIFIED` includes implementation and actual execution, not merely code inspection.

| # | Requirement | Classification | Actual evidence |
|---|---|---|---|
| 1 | Real browser → Next BFF → FastAPI → PostgreSQL booking/matching walkthrough | **VERIFIED** | `frontend/e2e/phase8-real-matching.spec.ts`; four full UI walkthroughs in `phase8-evidence/completion/browser-full.log` |
| 2 | Actual persistence of bookings, invitations, rejection and acceptance | **VERIFIED** | `real-flow-{320,390,768,1440}.json`: independent read-only PostgreSQL connections after each stage, not API response echoes |
| 3 | Accepted invitation produces correct authorized assignment | **VERIFIED** | DB booking status `accepted`, assigned technician ID equals accepted-offer recipient, matching state `accepted`, acceptance event; recipient opens exact-address detail successfully |
| 4 | Competing technicians cannot accept one booking | **VERIFIED** | Real concurrent browser BFF POSTs return `[200,409]`, exactly one DB accepted offer; `real-race-booking.json`; barrier-synchronized independent-transaction PostgreSQL test also passes |
| 5 | One technician cannot accept conflicting bookings | **VERIFIED** | Two independent browser contexts for same signed technician identity send concurrent accepts for overlapping requests; `[200,409]`, one accepted booking, other still requested; `real-race-overlap.json`; PostgreSQL race regression also passes |
| 6 | Exact-address privacy before/after assignment | **VERIFIED** | Unassigned and declined technicians get 404 for exact detail; offers omit address/contact/customer/problem/coordinates; accepting recipient gets 200 and exact persisted address; foreign customer remains 404 |
| 7 | Matching-specific accessibility, no disabled rules | **VERIFIED** | Full default axe analysis at manual form, review, pending matching, decline inbox, accept inbox and accepted detail at each of four widths: **24 successful audits**. No `disableRules`, excluded selectors or tag filtering in new suite |
| 8 | Booking/invitation mobile flows including 320px | **VERIFIED** | Complete flows at **320, 390, 768, 1440px**, horizontal-overflow assertions and pending/inbox screenshots at every width |
| 9 | Complete backend/frontend/browser reruns | **VERIFIED** | **479 backend + 99 frontend API + 344 browser passed**, 0 failures, 0 skips; static checks and production compilation pass; completion logs below |

### Other Phase 8 implementation boundaries

| Area | Classification | Meaning |
|---|---|---|
| Review, active category/service validation, manual address, persistent reference, duplicate protection | **VERIFIED** | Existing API tests plus real UI request creation and independent persisted readback; exactly one creation POST before explicit matching |
| Explicit geolocation/manual fallback | **VERIFIED** locally | Existing geolocation validation/permission tests pass in complete regression; new full walkthrough uses manual entry, never fabricated coordinates |
| Persistent matching, decisions, timeout enforcement, honest estimate fallback and privacy | **VERIFIED** locally | Complete API/PG/browser suites; matching seconds remain unavailable/null, five-minute invitation deadline is not arrival ETA |
| Optional secure photos after confirmation | **IMPLEMENTED** | Reuses private persisted-booking media path; no pre-booking staging; live storage upload is BLOCKED pending owner setup |
| Live Supabase auth/database/storage or map-provider verification | **BLOCKED** | Owner-deferred. No live project configured or contacted; connection availability is not setup authorization |
| Physical Android/production acceptance | **UNVERIFIED** | Browser viewport emulation is not a physical device; no production claim |
| Exhaustive load/performance testing and arbitrary simultaneous admin configuration edits | **UNVERIFIED** | Not implied by bounded queries or these acceptance races; not one of the nine required local completion checks |

### Real-local harness and trust boundary

Added test-only `backend/tests/support/phase8_server.py`, reusing Phase 7/6's explicit test-environment, database-name and Unix-socket guards. It seeds **only offline test identities and declared technician eligibility/weekly schedules**, not bookings, invitations or assignment results. The isolated fixtures are not real technician availability and cannot be loaded by the production app entry point.

A minimal `/auth/v1/user` endpoint exists **only in that test harness** so the real Next session/CSRF bootstrap can verify the ephemeral signed identities locally. It calls the real JWT signature/issuer/audience verifier. It does not issue tokens, implement provider login, or fake a booking/matching response. Next receives a process-only loopback auth URL and a non-provider fixture marker; no real provider credentials/configuration are involved. The offline identity boundary is explicit: this verifies application integration, not live Supabase authentication.

The new browser suite has **zero `page.route`/`context.route` interceptions**. It uses actual session/CSRF responses, secure HttpOnly access cookies, actual Origin/CSRF-enforced BFF mutations and actual backend authorization. The race cases send simultaneous real BFF requests from browser JavaScript. `phase8_snapshot.py` opens independent read-only PostgreSQL sessions after each step, checking committed booking/offer/event rows. Snapshots omit precise addresses/contact and tokens; screenshots show only explicitly isolated test records.

New tests explicitly use `ignoreHTTPSErrors: false`. The disposable localhost certificate was already valid; its existing certificate was imported into the sandbox test user's NSS trust store and used by the disposable gateway and API. Node trusts that same local certificate through `NODE_EXTRA_CA_CERTS`. No TLS verification was disabled, no ignore-certificate Chromium switch was used, and production TLS policy was untouched. Older pre-existing regression contexts retain their original settings; they were not weakened for this work.

### Completion rerun results

| Check | Result | Evidence under `phase8-evidence/completion/` |
|---|---|---|
| Full backend with disposable PostgreSQL tests enabled | **479 passed, 0 failed, 0 skipped**, one pre-existing Starlette/httpx deprecation warning | `backend-full.log` |
| Frontend API/auth/config tests | **99 passed, 0 failed, 0 skipped** | `frontend-api.log` |
| Entire browser suite, all real-local guards enabled | **344 passed, 0 failed, 0 skipped**, 8.5 minutes; includes all six new real-local cases | `browser-full.log` |
| Ruff, Python compilation, pip dependency consistency, ESLint, TypeScript | **PASS** | `static.log` (compileall also executed successfully) |
| Next production build containing accessibility fix | **PASS** | `build.log` |
| npm production audit | **0 vulnerabilities** | `npm-audit.log` |
| Fresh acceptance database migrated through 0020 | **PASS** | `migration-final.log`; complete backend also reruns migration up/down/drift tests |

### Defect found and fixed during completion

The first six-case real-local attempt had **3 passed / 3 failed** (`completion/real-first.log`). The 320px flow and both BFF races passed. Later flows encountered an existing assigned-booking card whose `<dl>` contained icon/span groups without `<dt>/<dd>`, once the earlier accepted job appeared in the queue. Full axe correctly reported serious `definition-list` violations. Fixed `TechnicianBookingListPage.tsx` to use real labelled definition groups with screen-reader term labels, keeping the icons and visual layout. No accessibility rule or assertion was disabled. A fresh disposable DB/new signed sessions and the rebuilt production frontend then passed the entire **344-test** suite, including all four viewport flows.

### Preservation and changed files for this completion request

New files: `backend/tests/support/phase8_server.py`, `backend/tests/support/phase8_snapshot.py`, `frontend/e2e/phase8-real-matching.spec.ts`, and completion evidence. Production code change is limited to the semantic definition-list fix in `TechnicianBookingListPage.tsx`; this report is updated in place. No schema, booking/matching business logic or provider settings were changed in this completion pass.

The request-start hash inventory was stored before edits. A regression screenshot refresh of earlier Phase 7 evidence was saved separately under this phase's completion evidence, and the original prior-phase screenshot was restored byte-for-byte from its request-start copy. Existing dirty code and historical evidence remain preserved. See `completion/preservation.json` for final inventory comparison.

## Reuse and scope

Reused existing FastAPI authentication/authoritative roles/account standing, CSRF/origin-protected BFF, SQLAlchemy booking/address snapshots, active service catalog, technician skills/coverage/approval, weekly availability, assignment overlap checks, booking row versions and locks, idempotency records, booking audit events, accepted-stage address authorization, secure booking media infrastructure, and explicit-action browser geolocation. Existing routes, customer and technician dashboards, media and location-sharing features were retained. No Phase 9–60 feature work was introduced.

Mandatory initial inspection and preservation inventory preceded edits. The Phase 7 report/evidence and relevant booking/catalog/auth/profile/availability/coverage/schema/migration/frontend code were inspected. `phase8-evidence/preservation.json` compares the pre-Phase-8 file hashes: **629 existing files, zero missing, 16 modified**. Existing dirty work is preserved; the overall Git diff includes earlier phases and must not be interpreted as this phase's file list.

## Implementation

### Booking and location

- Customer selects an active category/service, describes the problem, chooses an owned saved address or enters a manual service address and preferred window.
- Added a review step before the create POST. Editing returns to the existing form. Confirmation uses the existing persisted booking idempotency key and a synchronous double-tap guard. Uncertain retries reuse the key rather than pretending success.
- Optional `category_slug` is validated against the selected active service/category. Existing consumers can omit it.
- Responses expose a deterministic persistent unique reference: `FN-` plus the complete upper-case booking UUID. Customer detail displays it, with a legacy fixture fallback to UUID.
- Optional photos remain on private persisted-booking detail using existing secure storage infrastructure; this phase does not implement pre-booking upload staging. Storage unavailability is honestly surfaced. No storage provider is invented.
- Existing one-shot browser geolocation remains explicit-action only, with validation, permission-denial/manual fallback and coordinate clearing when address text changes. No background tracking or invented geocoding is added.
- No new map provider, browser map credential, live map results, technician location or arrival estimate is introduced. The create/review path works with manual address entry. Live map/provider acceptance is BLOCKED/deferred, not verified.

### Persisted matching and genuine decisions

New migration **0020_booking_matching**, parent **0019_auth_sessions_language**, adds:

- `booking_matching`: booking primary/FK, round state, positive attempt, start and expiry timestamps.
- `booking_match_offers`: UUID identity, booking and technician FKs, positive attempt, constrained state, created/expiry/response times; uniqueness on booking/attempt/technician; inbox and round indexes.

Matching round states: `offers_pending`, `no_candidates`, `expired`, `accepted`, `closed`; `not_started` is a response-only state. Offer states: `pending`, `accepted`, `declined`, `expired`, `withdrawn`.

Customer explicitly chooses **Find Technician**. Creation alone never assigns a technician or starts matching. Repeated starts during an active round return the current round. Invitations expire after five minutes. Expiry is enforced at decision time and lazily persisted/audited on customer status/start reads, not by a new scheduler. Customers may start another round after expiry/no-match; technicians who declined this booking are excluded from subsequent rounds. There is no automatic assignment, SMS/push delivery, fabricated countdown or guarantee of supply.

Bounded candidate SQL checks active account/technician role, approved profile, active service and category, required skill, active exact normalized locality/city/state coverage and compatible PIN, explicit weekly availability, future requested window and conflicting assigned work. Coverage-row cap **200** (503 rather than silently declaring complete results above capacity), invitation cap **20**, overlapping-neighbor cap **1000**. Inbox evaluates at most 200 pending rows plus 1000 neighbors, with one shared schedule projection, then paginates; capacity failures are explicit. Declined-technician projection is distinct. Discovery's legacy candidate materialization now also has an explicit 500-row safety cap.

Where sufficiently accurate customer coordinates and declared coverage-center coordinates exist, geographic distance is used only for area-center ranking. Otherwise deterministic identifier ordering is used. Coverage centers are **not live technician positions**. Matching response provides explanatory criteria and **null estimated matching seconds** because reliable historical measurements do not exist. No arrival ETA is inferred from matching or the five-minute response deadline.

Acceptance locks the booking then technician profile, rechecks current eligibility/schedule/overlap, records the existing booking assignment/status events, marks one offer accepted and withdraws competitors. This reuses existing assignment state rather than creating a parallel job system. Rejection is persistent and leaves other eligible invitations actionable.

### Authorization and privacy

- Customer start/status routes load only the authenticated customer's booking.
- Technician inbox contains only current eligible offers addressed to that authenticated approved technician.
- Offer payload exposes offer ID, service title, city, preferred window/timezone, expiry and explanation. It deliberately omits booking ID, customer identity, exact address, contact, issue free text, coordinates and PIN.
- Booking ID is returned only on the accepting technician's successful decision. Existing accepted-stage authorization then controls detail/media/location access. Foreign-offer decisions return not-found; unassigned booking detail remains unavailable.
- Mutations require existing authentication/BFF CSRF/origin checks and UUID idempotency keys. Matching starts use the existing auth rate limiter. No new sensitive location logging was added.
- Concurrency tests prove competing offers for one booking cannot both commit, and one technician cannot accept two overlapping bookings in competing PostgreSQL transactions. These do not prove every possible race with simultaneous administrator eligibility edits.

## Endpoints

| Method | Path | Access |
|---|---|---|
| GET / POST | `/api/v1/customer/bookings/{booking_id}/matching` | Owning customer; POST requires idempotency key |
| GET | `/api/v1/technician/job-requests?limit=25&offset=0` | Approved authenticated technician; coarse eligible own offers |
| POST | `/api/v1/technician/job-requests/{offer_id}/decision` | Offer recipient, accept/decline, idempotency key |

Existing customer booking creation/detail/addresses and technician booking detail remain the authoritative booking APIs.

## Principal files added/modified in this phase

- Added `backend/app/{models,schemas,services}/booking_matching.py`, `backend/app/api/v1/booking_matching.py`, migration `0020_booking_matching.py`.
- Updated model/router registration, booking-management schema/service, marketplace overlap bound, discovery bound and readiness migration head.
- Added `backend/tests/test_phase8_matching.py` and `test_phase8_postgresql.py`; updated expected migration tables/head tests.
- Added `frontend/lib/api/booking-matching.ts`, `BookingMatchingPanel.tsx`, `TechnicianJobRequests.tsx`.
- Updated booking API types, `CustomerBookingCreatePage.tsx`, `CustomerBookingDetailPage.tsx`, `TechnicianBookingListPage.tsx`, and isolated `phase8-bookings.spec.ts` fixtures/assertions for new legitimate requests and review controls. No assertions were suppressed.

## Initial implementation verification results (historical)

Evidence files are under `docs/phase8-evidence/`. No credentials or token files were copied there.

| Check | Result | Evidence |
|---|---|---|
| Full backend, guarded disposable PostgreSQL enabled | **479 passed, 0 failed, 0 skipped**; one existing Starlette/httpx deprecation warning | `backend-full.log` |
| New matching and migrated PostgreSQL tests, final rerun | **25 passed** (22 matching API tests + 3 migrated PostgreSQL tests) | `matching-final.log` |
| Frontend API/config/auth tests | **99 passed, 0 failed, 0 skipped** | `frontend-api.log` |
| Full browser regression, real-local guards enabled | **337 passed, 0 failed, 0 skipped**, 6.5 minutes | `browser-renewed.log` |
| Expanded final booking browser suite | **8 passed, 0 failed**, including new 320px private invitation test | `booking-browser.log` |
| Ruff, Python compileall, pip dependency consistency | PASS | `static-checks.txt` |
| ESLint, TypeScript | PASS | `static-checks.txt` |
| Next production compilation | PASS with isolated existing local test host/process settings | `frontend-build.log` |
| npm production dependency audit | 0 vulnerabilities | `npm-audit.log` |
| Full SQLite migration upgrade/downgrade and drift checks | PASS in backend suite at 0020 | `backend-full.log` |
| PostgreSQL 0019→0020→0019→0020 preserves booking | PASS; real migrations, not create_all/stamp | `matching-final.log` |

The 337-test full browser result precedes the added eighth booking browser test; it must not be reported as a single 338-test full run. The final distinct declined-technician query change was covered by the final 25-test matching rerun; the complete backend suite was not rerun after that query-only change.

The initial regression harness used test identities and a disposable Unix-socket database, **not live Supabase**. Matching API unit tests use isolated identity overrides; PostgreSQL races use real independent transactions. The initial browser review/matching/invitation tests used test-only API route interception. These remain as isolated regression coverage, but the added completion suite above performs real un-intercepted application requests and closes the integration gap. No fixture fallback exists in production code.

### Failures encountered and corrected

1. Initial migration test expected-table set omitted the two new tables: corrected the expected schema; migration drift check passed.
2. Initial new-test Ruff run found 15 compact one-line conditional formatting errors: formatted normally; final Ruff passes.
3. Initial unconfigured production build correctly refused missing `FIXNEAR_ALLOWED_HOSTS`: rerun using existing isolated test process settings passed. No env file or production configuration was created.
4. Initial full browser run: **230 passed, 107 failed**. The disposable prior local TLS certificate had expired; Node reported `CERT_HAS_EXPIRED`, and real BFF calls returned 502. A new temporary local self-signed certificate was generated under `/tmp/fixnear-phase8`, the API and Node trust path were restarted, and all 337 tests passed. TLS verification was not disabled. The failed run is retained as `browser-full.log`; only `browser-renewed.log` is the successful full run.

## Remaining limitations after local acceptance completion

The former major gap (real-browser new matching walkthrough) and matching-specific accessibility/mobile gaps are **VERIFIED and closed** by the completion matrix above. No required local acceptance item remains failing, skipped or unverified.

- **IMPLEMENTED with limitation:** expiry uses lazy persistence plus hard decision-time enforcement, not an autonomous background dispatcher. Offer delivery requires technician inbox refresh. No reliable matching-time measurements exist; unavailable estimate is intentional and distinct from arrival ETA.
- **IMPLEMENTED with limitation:** optional photos attach to the private persisted booking after confirmation; no pre-submit staging was added.
- **UNVERIFIED / outside required local completion:** exhaustive capacity/load/query-count acceptance, arbitrary simultaneous availability/catalog/coverage administration during acceptance, physical Android and production rollout. The legacy administrator eligible-technician listing still has per-candidate eligibility checks; the new matching/inbox path is bounded and uses shared overlap projections.
- **BLOCKED / owner-deferred:** live Supabase, storage and map-provider verification. No credentials, actual provider setup, real technician supply, arrival/navigation or guaranteed availability claim is made.

**Phase 8's required local acceptance is complete.** This does not upgrade Phase 6, authorize Phase 9, or authorize commit, push, deployment or live-provider setup.

## Reproduction notes (disposable local infrastructure only)

Use a fresh `fixnear_test_*` PostgreSQL database on the guarded Unix socket; migrate with Alembic to head. Start `tests.support.phase8_server:app` with `APP_ENV=test`, `FIXNEAR_PHASE6_ISOLATED=1`, the local disposable `DATABASE_URL` and private temporary `FIXNEAR_PHASE6_TOKEN_FILE`. Run the built Next frontend against that TLS API, with the existing local host/origin allowlist, trusted localhost certificate, and test-only loopback offline `/auth/v1/user` bridge. The gateway forwards local HTTPS 3443 to Next 3000. Trust the disposable CA in Chromium's local test trust store and Node; do not disable certificate validation. No env file is required.

The final browser command from `frontend/` used the existing Chromium binary/library settings and `--workers=1`, all prior `FIXNEAR_E2E_REAL_*` guards plus `FIXNEAR_E2E_PHASE7=1`, and:

- `FIXNEAR_E2E_PHASE8=1`
- `FIXNEAR_PHASE8_TOKEN_FILE` pointing to the private harness-generated token file, as do the Phase 4–7 token-file variables
- `FIXNEAR_PHASE8_DATABASE_URL` pointing to the same disposable socket database for independent readback

Run `npm run test:e2e -- --workers=1`. Repeating the complete run needs a fresh database/harness because earlier tests persist edits and revoke dedicated logout sessions. Never use a real project database or store test token files in the repository. Full backend invocation is unchanged from Phase 7 with `FIXNEAR_TEST_POSTGRES_URL` set to a separate guarded disposable suite DB and `FIXNEAR_TEST_PG_BIN` set to the bundled local PostgreSQL tools.
