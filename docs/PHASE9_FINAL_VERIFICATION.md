# Phase 9 — HomePassport & Warranty Management

## Classification: requested final-gap closure IMPLEMENTED / VERIFIED locally

The **six requested final-gap closure items are implemented and locally verified**. Bounded related-history pages and searchable paged selectors replace the earlier safety-only limit and first-page-only forms. Real browser → HTTPS Next BFF → FastAPI → migrated PostgreSQL acceptance now includes linked booking completion and actual private filesystem upload/retrieval at all four requested widths. No Phase 10 work was started.

This is **local acceptance**, not a claim that every legacy workflow, concurrency interleaving, physical device or live provider is verified. The explicit residual limits below remain. The previous partial report and evidence are preserved in the request-start snapshot and existing evidence; current results supersede its four principal closure gaps.

Phase 1–5 and Phase 7 retain their earlier local classifications; Phase 8 required local acceptance remains verified. **Phase 6 remains PARTIALLY COMPLETED**, with live Supabase authentication pending. Nothing here claims live-provider or production verification.

## Inspection and preservation

Before editing, inspected branch, HEAD, full `git status --short`, the Phase 8 report and evidence, existing HomePassport/appliance/warranty models, schemas, services, routes, migration 0006, secure private-media authorization, booking association/completion hooks, existing tests and frontend pages. README already described a substantial Phase 9 system; this work extends that system rather than recreating it.

Work stays on `arena/7d337823-fixnear`, unchanged HEAD `691538b43f42a326912d4fde683275ba655e0269`. A request-start SHA256 inventory and full status were saved before edits under `/tmp/fixnear-phase9/`. No reset, clean, stash, branch switch, commit, push or deployment was performed. No `.env` or `.env.local` was created. Existing code and historical evidence are preserved; see `phase9-evidence/preservation.json` for the earlier comparison and `phase9-evidence/closure/preservation.json` for this request. The new request-start inventory contains 722 files; none are missing. Prior evidence overwritten by the browser suite was restored, with fresh copies retained separately.

## Existing functionality reused

- Existing owner-scoped appliance registry: name, backend-constrained category, brand/model, optional serial, purchase/installation dates, price, seller and notes; archive/restore and deletion retention rules.
- Existing manufacturer, extended, repair/service and replacement-part warranties, provider/reference, recorded dates/terms, verification status and computed coverage/claim states. No warranty is automatically invented for an appliance.
- Existing permanent verified service history from completed quote-approved bookings, separate customer-reported history, parts records and correction audit.
- Existing private document/photo intent, upload-validation, quarantine/scanner, download authorization/grant and cleanup infrastructure. No parallel upload or public document URL system was introduced.
- Existing auth/account standing/roles, session BFF, CSRF/origin checks, idempotent creation, booking assignment privacy and completed-booking appliance linkage.
- Existing HomePassport overview/detail/forms, warranty list/detail, private document pages, loading/error/empty states and dashboards. Existing claims/reminders were retained, not expanded into another phase.

## Changes in this phase

### Household profile

Added an optional **single household profile per customer**, using the existing customer identity as primary key. The profile has a private name and optional notes, timestamps and a nonempty-name constraint. Parent customer-row locking serializes first creation and updates on PostgreSQL. Household changes are audited without placing private values in request logs.

The HomePassport overview now includes a responsive profile form with load/save/success/error/reload states. The household is intentionally a private household label, not a duplicate address book or a multi-household membership system. It is never returned to technicians.

### Appliances and booking integration

- Published the existing backend category taxonomy through a customer-authorized categories endpoint. Appliance forms load those allowed values; categories are not manufactured production rows or manufacturer listings.
- Added appliance creation/update audit events.
- Added server pagination for appliance lists and page controls on the household list and booking appliance selector.
- Added optional selection of an owned active HomePassport appliance in booking creation and review; the existing booking service remains authoritative for owner/archived validation.
- Booking detail returns a minimal appliance projection only at the authorized exact-detail stage: name, category, brand, model. **No serial, private appliance notes, warranties or document URLs** are included. Customers/admins and appropriately accepted assigned technicians use existing booking access rules.
- Reused the existing completion hook; it creates the linked verified repair-history record, rather than a second job/history system.

### Warranty records and history

- Added explicit **seller warranty** support to the existing warranty type, DB constraint and frontend selectors/display labels.
- Added an `expiring_soon` boolean calculated server-side for recorded coverage ending within 30 days, including expiry day. Existing `active` status semantics are preserved; the UI separately says “Expires within 30 days.” Future-start coverage remains upcoming, expired coverage remains expired, and no missing warranty dates are invented.
- Warranty changes lock the warranty row and preserve previous provider/reference/dates/terms/verification in a private revision record. The update and revision commit in the same transaction. Existing verification is reset to `unverified` after customer edits so old verification cannot certify different terms.
- Added a paginated owner-only history endpoint and warranty-detail history display with navigation/reload/error states.
- Fixed a validation hole: clearing `reference_number` no longer bypasses validation of other required patch fields.
- Warranty-list serialization now batches related claims/appliances/parts, with a query-count regression test instead of one query chain per warranty. Overview counts are SQL aggregates with latest-claim subqueries rather than loading all warranties and querying claims one by one.

### Collections and accessibility

- Appliance, warranty and document list APIs now default to 50, allow limits 1–100, and bound offsets to 100000. Primary pages have previous/next controls; history pages use 25.
- Appliance detail now independently paginates **service history, replaced parts, warranties, reminders and documents**: default 25, limit 1–100, offset 0–100000. Date plus UUID ordering resolves ties. Each SQL query fetches at most limit+1 and returns `pages.{collection}.{offset,limit,has_more}`; previous/next controls expose every bounded page. Ownership is checked before querying related rows. The former 200-row/503 safety-only behavior is removed.
- Appliance selectors in **booking, warranty and document forms**, plus the document warranty selector, share a server-paged searchable native select. Requests use 25 rows, a 200ms debounce, cancellation, literal case-insensitive search, scoped filtered totals, and stable selection across pages/searches. Loading, empty, error/retry, keyboard and mobile states are explicit. No entire collection is fetched. Replaced-part warranty selection independently pages 25 parts with loading/error/retry controls.
- Offset pagination guarantees deterministic ordering for unchanged data, not a frozen snapshot during concurrent insertions. The explicit maximum offset is retained; this does not promise unlimited archival traversal beyond the documented API bound.
- Fixed the warranty guidance `<aside>` with a unique accessible label after full default axe detected duplicate complementary landmarks at desktop width. No axe rules or assertions were disabled.

## Migration

**0021_household_seller_warranty**, parent **0020_booking_matching**:

1. `household_profiles`: owner customer PK/FK with cascade, private name/notes, timestamps and nonempty name check.
2. `warranty_revisions`: UUID PK, warranty FK, nullable actor FK, previous-values JSON, timestamp and warranty lookup index.
3. Extends the existing warranty-type constraint to permit `seller`; does not seed warranty records, providers, brands or fake dates.

SQLite migration upgrade/downgrade and drift tests pass. A new migrated-PostgreSQL test upgrades from 0020 with existing appliance/warranty data, preserves the original row, writes a household and warranty revision, reopens sessions for readback and runs Alembic drift checking. The migration refuses downgrade while seller warranties exist instead of silently relabelling or deleting that coverage. Revision-history retention on an intentional downgrade is not promised.

## API changes

All customer routes below are under `/api/v1/customer/homepassport` and retain authoritative backend authentication/ownership.

| API | Change |
|---|---|
| GET `/household` | Own profile or null, never another customer's |
| PUT `/household` | Strict validated own-profile create/update |
| GET `/categories` | Existing backend appliance taxonomy |
| GET `/appliances?limit=&offset=&include_archived=&q=` | Paginated own appliances |
| GET `/warranties?limit=&offset=&q=` | Paginated own warranties, batched serialization |
| GET `/documents?limit=&offset=` | Paginated own private metadata, no public download URLs |
| GET `/warranties/{id}/history?limit=&offset=` | Paginated prior terms, owning customer only |
| Existing warranty create/update/detail | Seller type, computed expiry flag, retained revisions and verification invalidation |
| Existing booking create/detail | Optional appliance selector in UI; authorized minimal appliance response |

## Security/privacy verification

- New household tests cover create/update, one-row persistence, audit, foreign-customer isolation, forbidden technician reads/writes and strict extra-field/length/blank validation.
- New warranty tests cover seller coverage, active/expired/expiry boundaries, private revisions, cross-customer history denial, verification reset and rollback on invalid dates/patches.
- Existing full-suite HomePassport tests cover appliance ownership/edit/archive/delete rules, invalid dates, unauthorized access, private document access, unavailable storage, completed verified history and customer-reported history distinctions.
- New completed-service test checks the correct appliance history link and minimal booking projection; serial/notes are absent from booking payloads.
- Full Phase 8 real-local privacy and competing-acceptance browser tests are retained in the browser regression run. No change was made to assignment/disclosure policy.
- New real-local HomePassport browser tests use actual HTTPS Next BFF → FastAPI → migrated PostgreSQL, actual CSRF bootstrap and guarded offline signed identities, **no route interception**. The offline identity harness is not live Supabase verification. `ignoreHTTPSErrors` is false for these new tests; the existing disposable trusted TLS infrastructure was reused without weakening verification.
- Document access continues through private-media authorization. Tests of adapters/local objects are not claims of live storage-provider acceptance. Private references/serials are never public frontend configuration.

## Previous verification results (historical; superseded by closure rerun)

Evidence is in `docs/phase9-evidence/`. All full suites finished. Passing suites do not erase the implementation/acceptance gaps below.

| Check | Result | Evidence |
|---|---|---|
| Full backend, disposable PostgreSQL enabled | **493 passed, 0 failed, 0 skipped**, one existing Starlette/httpx deprecation warning | `backend-full.log` |
| New extension API tests | **13 passed**; included in full 493 | `new-tests.log` |
| New migrated PostgreSQL preservation/revision test | **1 passed**, included in full 493 | `backend-full.log` |
| Frontend API/auth/config/unit tests | **99 passed, 0 failed, 0 skipped** | `frontend-api.log` |
| TypeScript, ESLint, Ruff, compileall, pip check | **PASS** | `frontend-static.log`, `static.log` |
| Next production build | **PASS** using existing isolated local process settings, no env file | `build.log` |
| npm production dependency audit | **0 vulnerabilities** | `npm-audit.log` |
| Initial new real-local browser tests | **3 passed, 1 failed** on duplicate landmark at 1440px; fixed guidance label | `browser-new.log` |
| First complete browser run | **347 passed, 1 failed**; Phase 8 hard-coded date was no longer future | `browser-first-full.log` |
| Final complete browser rerun | **348 passed, 0 failed, 0 skipped**, 8.1 minutes | `browser-full.log` |

The date-sensitive Phase 8 test now generates a future date and asserts that exact value, retaining its review/creation assertions. Its test-only API fixture also explicitly handles the newly legitimate optional appliance-list GET; this is not used as the real-local Phase 9 acceptance flow.

New real-local browser tests cover household save/reload, appliance form/create/reload, seller-warranty create/expiry indicator, warranty edit/private history/reload at **320, 390, 768 and 1440px**, with horizontal-overflow checks and **full default axe rules**. Each flow has five axe audit points (**20 successful full-default-rule audits** across the four widths). Screenshots show only explicitly isolated test data, not production records. `persistence-counts.json` independently queries the disposable PostgreSQL database for migration revision and committed household/seller-warranty/revision counts, without exporting private notes or documents.

## Final-gap closure verification (current)

All commands completed; full suites ran against fresh guarded disposable fixtures. No assertions, axe rules, authorization, CSRF, TLS checks or rate limits were disabled. Evidence: `phase9-evidence/closure/`.

| Check | Current result | Evidence |
|---|---|---|
| Full backend with PostgreSQL migration tests | **495 passed; 0 failed; 0 skipped** | `backend-full.log` |
| Focused HomePassport/closure backend | **37 passed** | `targeted.log` |
| Frontend API suite | **99 passed; 0 failed; 0 skipped** | `frontend-api.log` |
| Full browser suite, all real-local guards enabled | **352 passed; 0 failed; 0 skipped** (13.9 minutes) | `browser-full.log` |
| TypeScript / ESLint | **PASS** | `frontend-static.log` |
| Production build | **PASS** | `build.log` |
| Ruff / compileall / pip dependency consistency | **PASS** | `backend-static.log` |
| Production npm dependency audit | **0 vulnerabilities** | `npm-audit.log` |
| Fresh PostgreSQL migration through 0021 | **PASS**, preservation/drift tests included in full backend | `migration-final.log`, `backend-full.log` |
| No missing request-start files / branch and HEAD unchanged | **PASS** | `preservation.json` |

One existing Starlette/httpx deprecation warning remains. It is not suppressed. The first targeted browser attempt passed two widths and failed two because rapid API fixture creation legitimately triggered rate limiting. `browser-targeted.log` retains these failures. The test now spaces test cases by 61 seconds, respecting the unchanged default window. The complete final rerun passed all four widths, and its API log contains **zero 429 responses**. It does not retry or hide failed assertions.

### Real-local acceptance evidence

`frontend/e2e/phase9-acceptance.spec.ts` runs at **320, 390, 768 and 1440px**, without route interception, with actual signed offline identities and `ignoreHTTPSErrors: false`:

1. Creates 26 appliances through authorized real endpoints, finds the intended appliance through server search, and creates 26 customer-reported history rows. Navigates the detail history's second page. Backend separately traverses **213 tied-date records beyond the former 200 cap**, asserting exact stable IDs, no duplicates/omissions, <=25 rows and <=12 SELECTs per request. Invalid bounds and foreign owner access are rejected.
2. Navigates booking selector pages and search, selects the intended appliance, creates/reviews/confirms the linked booking, requests matching, accepts as an eligible technician, starts inspection, sends a quote, approves it as customer, starts work and completes the booking. Reads the resulting **fixnear_verified** history and independently queries PostgreSQL to confirm the booking/appliance/history IDs agree.
3. Rejects foreign-customer detail reads and appliance-booking linking, plus warranty linking to another customer's unrelated booking. No client-side role trust is used.
4. Uses the document UI and actual XHR PUT, confirmation, existing **LocalObjectStore**, and authenticated download UI. Creates an appliance-associated private document, reads the real 0600 filesystem object independently, and compares its SHA256 to authorized bytes retrieved through the BFF and the browser-downloaded file. This is neither a fake adapter nor cloud-provider verification. The fixture is clearly marked isolated test material, not a real invoice/warranty.
5. Denies other-customer and technician authorization/association attempts; rejects disallowed types and oversized intents; uploads actual spoofed-image bytes and verifies rejection plus denied retrieval. Public document metadata contains no storage key, token, public URL or download URL. Retrieval has `Cache-Control: no-store`. Log checks find no local storage root, private serial, download secret or upload-token header. No credentials/private config are copied into evidence.
6. Runs **24 full-default-rule axe audits** across these four widths (six per flow), plus the existing **20** HomePassport household/warranty audits: **44 Phase9 full-default axe audits** total. No horizontal overflow is allowed. Evidence includes `private-vault-{width}.png`, `repair-history-{width}.png`, `acceptance-{width}.json` and `privacy-checks.json`.

The isolated readback helper `backend/tests/support/phase9_readback.py` refuses non-disposable/non-socket databases and non-temporary object directories. It exports IDs, status, hashes, byte counts and file mode only, not object keys or document contents.

## Requirement classifications and residual limits

| Requirement | Classification | Limits |
|---|---|---|
| Requested nested detail pagination | **IMPLEMENTED / VERIFIED** | Stable bounded independent pages; not a cross-request snapshot during concurrent writes |
| Large appliance selectors; document warranty selector | **IMPLEMENTED / VERIFIED** | Native keyboard-accessible select, backend search/paging, loading/empty/error/retry; never loads full collection |
| Real browser linked booking through completion/history | **IMPLEMENTED / VERIFIED** | Actual local BFF/API/PostgreSQL; four widths; independent persistence readback |
| Actual private upload/storage/retrieval | **IMPLEMENTED / VERIFIED locally** | Existing filesystem store; type/size/content rejection, authorization and hash equality; appliance association exercised |
| Full backend/API/browser/static/build/migrations | **VERIFIED** | 495 / 99 / 352 passing; full default axe |
| Household and warranty history/expiry | **IMPLEMENTED / VERIFIED locally** | Prior features retained; no manufactured coverage or provider guarantee |
| Legacy claim/reminder/admin workflows beyond these closure items | **UNVERIFIED as comprehensive scale acceptance** | Retained regression passes are not proof that every legacy path is collection-scale optimized |
| Concurrent appliance-date edits / admin-verification versus customer-term races | **UNVERIFIED as dedicated concurrency acceptance** | Do not infer race verification from sequential API tests |
| Every appliance edit/photo/history state at every width | **UNVERIFIED as exhaustive state coverage** | Specified closure flows and audit points pass; not every possible state |
| Live Supabase authentication | **BLOCKED / owner-deferred** | Phase6 remains PARTIALLY COMPLETED; no live configuration performed |
| Live cloud storage / production malware protection | **BLOCKED / UNVERIFIED** | Local deterministic scanner is development-only, not production malware protection; no live-provider claim |
| Physical Android/device acceptance | **UNVERIFIED** | Chromium viewport emulation is not physical-device verification |

The requested six final-gap closure items have local evidence. The residual items above are deliberately not converted into blanket production or exhaustive Phase9 acceptance claims. No physical Android, real manufacturer warranty, production readiness, notification delivery, FixAI or Phase10 claim is made.

## Files added/changed

Added:
- `backend/app/models/household.py`
- `backend/migrations/versions/0021_household_seller_warranty.py`
- `backend/tests/test_phase9_homepassport.py`
- `backend/tests/test_phase9_postgresql.py`
- `frontend/features/homepassport/components/HouseholdProfilePanel.tsx`
- `frontend/e2e/phase9-homepassport.spec.ts`
- This report and `docs/phase9-evidence/`.

Modified: HomePassport model registration/type constraint, schemas/routes/services, booking detail schema/service; migration-head/readiness expectations; HomePassport API/types/helpers and overview/form/detail/warranty/documents components; booking create/customer-detail/technician-detail components; Phase 8 test-only fixture/date handling. `phase9-evidence/preservation.json` is the exact request-relative changed-file list, rather than the much larger cumulative Git diff from earlier phases.

## Reproduction notes

Use a fresh **guarded disposable Unix-socket** `fixnear_test_*` PostgreSQL database, migrate to head, and reuse the existing `tests.support.phase8_server:app` offline signed-identity harness with its explicit `APP_ENV=test` and `FIXNEAR_PHASE6_ISOLATED=1` guards. No new production/test bypass is added to the application. Run the built frontend with the existing isolated local host/origin/TLS settings, and private token files outside the repository. Never point this harness at a real project or live database.

Full backend uses `FIXNEAR_TEST_POSTGRES_URL` and `FIXNEAR_TEST_PG_BIN` as in Phase 8. Full browser uses all earlier real-local guards plus `FIXNEAR_E2E_PHASE9=1` and `FIXNEAR_PHASE9_TOKEN_FILE` for the same private harness-generated tokens. Enable Phase 8's database-readback URL against the same disposable acceptance DB. Run `npm run test:e2e -- --workers=1`. Repeated full browser runs require fresh fixtures/sessions because prior tests persist changes and revoke dedicated logout identities. No env file is required.

### Files changed in this final-gap closure request

- Backend: `app/api/v1/homepassport.py`, `app/schemas/homepassport.py`, `app/services/homepassport.py`; new `tests/test_phase9_pagination.py` and `tests/support/phase9_readback.py`.
- Frontend: `lib/api/homepassport.ts`; `ApplianceDetailPage.tsx`, `WarrantiesPageContent.tsx`, `DocumentsPage.tsx`, `CustomerBookingCreatePage.tsx`; new shared `PassportRecordSelector.tsx`, `e2e/phase9-acceptance.spec.ts`, and clearly isolated `e2e/fixtures/private-record.png`.
- This report and `docs/phase9-evidence/closure/`. Existing historical dirty work retained; no commit/push/deploy.

Enable `FIXNEAR_E2E_PHASE9_CLOSURE=1`, `FIXNEAR_PHASE9_DATABASE_URL` and `FIXNEAR_PHASE9_OBJECT_DIRECTORY` only for the guarded local acceptance harness. Configure existing storage with `STORAGE_PROVIDER=local`, `STORAGE_SCANNER_MODE=deterministic`, a private temporary `STORAGE_LOCAL_DIRECTORY` and strong private `STORAGE_DOWNLOAD_SECRET`; keep secrets outside the repository. This deliberately does not enable production storage. The closure suite requires the same trusted TLS/BFF/session setup and fresh fixtures described above.
