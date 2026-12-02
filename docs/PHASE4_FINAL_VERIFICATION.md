# Phase 4 — Customer Dashboard

## Final status: COMPLETED AND VERIFIED LOCALLY

Verification date: 2026-11-30 UTC. This is local acceptance of the customer dashboard, not certification of a deployed service, external identity provider or later roadmap phases.

## 1. Initial repository and working tree

- Repository: `cybervault-Hacky/fixnear`, `/home/user/fixnear`.
- Branch: `arena/7d337823-fixnear`.
- Initial and final HEAD: `691538b43f42a326912d4fde683275ba655e0269`.
- Read the Phase 1, 2 and 3 final verification reports and inspected the actual working tree before editing. The repository matched their important limitation: the existing customer overview/profile/address/activity experience was still demo-backed; several HomePassport, warranty, support and booking pages already used real APIs. The earlier reports did not certify the demo overview as a completed production customer dashboard.
- The initial working tree already contained modified README/backend foundation files, CI/development tools/tests, the homepage and service discovery implementation, tests, reports and screenshots. It was intentionally not clean. No reset, stash, checkout, commit, push or merge was used.
- Inventoried **489 initial tracked/untracked nonignored files** by SHA256 at `/tmp/fixnear-phase4-baseline.json` before Phase 4 changes.

Inspected App Router dashboard/layout/routes, shared shell/navigation/tokens, BFF cookie and CSRF forwarding, login/session handling, backend identity/role dependencies, account profile, booking list/detail/lifecycle, HomePassport overview/appliance/history/warranty services, models, migrations/seed, test fixtures, PostgreSQL test guards, API tests and browser suites.

## 2. Existing features discovered and reused

| Feature | Initial state | Phase 4 treatment |
|---|---|---|
| `/dashboard` overview | Demo data and local context | Replaced with authenticated API-backed customer home |
| Sidebar/mobile drawer/focus trap | Working shared layout | Extended existing shell/frame instead of duplicating navigation architecture |
| BFF and auth cookies | Existing secure server-managed architecture | Reused without weakening cookie, origin, CSRF or upstream policy |
| Database roles/profile | Working backend authorization | Reused verified identity and grants; added strict customer-only summary authorization |
| Customer bookings | Working owner-scoped list/detail/create flows | Linked to real routes; dashboard uses bounded minimal projections of the same records |
| HomePassport/appliances/history | Working owner-scoped APIs and pages | Reused actual models and destinations; no duplicate household system |
| Warranties/claims/documents/support | Working account-linked pages/APIs | Retained and linked genuine destinations |
| HomePassport overview query shape | Some unbounded warranty reads/per-record queries | Did not reuse that helper for the dashboard aggregate; added a bounded read-only projection |
| Legacy profile/address/activity samples | Existing explicit session-only demos | Preserved source and routes, excluded from real customer navigation/data |
| Customer profile editing/language settings | No general customer update/preferences API found | No fake edit form or invented language preference; real account overview plus existing password recovery |
| External provider login | Not locally configured/certified | Not simulated in production; isolated JWT test harness used only for automated integration |

## 3. Implemented customer experience

### Protected customer home

`/dashboard` now obtains its information from `GET /api/backend/v1/customer/dashboard`, through the existing BFF to FastAPI. It has a loading/checking state, retryable error state, explicit forbidden state and a safe login redirect on 401. No sample records or success statistics substitute for failed data.

The home displays:
- A neutral or profile-based greeting and the backend's service date.
- Primary **Book a Service** action into the established `/services` discovery flow.
- Actual upcoming/active request counts, active appliance count and recorded warranty count.
- Seven functional quick actions: Book a Service, My Bookings, My Home/HomePassport, Service History, Warranties, Account Settings, Help & Support.
- Separate upcoming, active and recently completed booking previews.
- Actual recent service history, clearly distinguishing customer-reported and FixNear-verified entries.
- Actual appliance preview and registration entry through existing HomePassport.
- Actual warranty preview/status/expiry with genuine detail links.
- Minimal authenticated account information: available display name and only an email recorded as verified by the existing account model.

### Booking semantics

No lifecycle values were invented. `requested`, `assigned`, `accepted`, `inspection_pending`, `quote_pending`, `quote_rejected`, `approved`, `in_progress`, `completed` and `cancelled` remain existing model values.

For this overview:
- **Upcoming** means nonterminal requested/assigned/accepted requests whose preferred date is today or later in the service timezone.
- **Active** means other nonterminal requests, including overdue early-stage requests. These groups do not double-count one another.
- **Completed** means the actual `completed` lifecycle state.
- Preferred date/window is explicitly labeled as requested, not a confirmed appointment.
- Assignment is an actual boolean derived from the booking's assigned technician field. No technician name/availability is fabricated, and no technician account identifier is exposed in this summary.
- Completion timestamps come from actual lifecycle events, not guessed from the last update timestamp. No completion date is invented when the event is missing.
- Shortened UUID-derived booking references are clearly labeled as shortened references; no separate fictional reference number is generated.
- Relevant links open the actual booking detail/status/quote workflow. No booking is automatically created by opening the dashboard.

### Genuine destinations

- `/services` → established real catalog/guide/request flow.
- `/bookings` and `/bookings/[id]` → existing owner-scoped booking experience.
- `/dashboard/homepassport` and `/dashboard/homepassport/[id]` → existing appliance registration/records.
- `/dashboard/warranties` and `/dashboard/warranties/[id]` → existing warranty vault/details.
- `/dashboard/history` → newly composed read-only recent history/completed work view, linking existing full booking/HomePassport records.
- `/dashboard/account` → authenticated account information and existing `/forgot-password` recovery flow. Profile editing and preference editing are explicitly unavailable rather than simulated.
- `/dashboard/support`, plus existing claims/documents links → real established account features.

No second service catalog, HomePassport, warranty vault, booking form, payment flow or technician dashboard was introduced.

## 4. Backend/API and database architecture

Added one endpoint: **`GET /api/v1/customer/dashboard`**.

Why a new endpoint was appropriate:
- Existing endpoints could supply individual areas but returned more personal/detail data than this home needs.
- The existing HomePassport aggregate performs unbounded warranty reads and per-record latest-claim queries; reusing it would not meet this dashboard's bounded/N+1 requirements.
- A minimal projection over existing tables avoids duplicating domain state or fetching a large private record set into the browser merely to calculate counts.

Implementation:
- Verified backend identity resolves the active application user and database grants using existing dependencies.
- The endpoint accepts **no customer identity parameter**. Browser-supplied customer IDs do not select ownership; every predicate uses the verified actor's ID.
- Strict role check requires exactly the customer role. Technician/admin-only and mixed customer+technician/admin accounts cannot read this summary. Existing unrelated role APIs were not broadened or rewritten.
- Missing customer profile or inactive application account is denied, not populated with fabricated defaults.
- All queries are owner-scoped. No addresses, coordinates, serial numbers, phone numbers, authentication metadata, account IDs or tokens are included in the summary contract.
- Three-row limits for each booking/appliance/warranty preview; five-row history limit. Counts remain actual database counts rather than preview lengths.
- Latest warranty-claim state and completion events use correlated SQL expressions, not per-row database calls. Warranty status uses the existing `compute_warranty_status` helper.
- Archived appliances, their history and appliance-linked warranties are excluded from this active-household overview; legitimate booking-only warranties remain eligible.
- Read-only request-scoped database session; no inserts/updates/commits in the dashboard service.
- Backend Pydantic response validates lifecycle/category/source/status types and maximum preview sizes. Frontend validates unknown response structure, IDs, counts, dates, required fields and list bounds before rendering.
- Private/no-store response; existing BFF private/no-store cookie behavior retained.
- Database failure propagates to the existing generic server error path. Tests verify no false successful empty response.

**Database/schema changes: NONE.** Applied all 18 existing Alembic revisions to a new disposable PostgreSQL database `fixnear_test_phase4` for integration testing. No migration revision, production schema or production data was changed.

## 5. Authentication, authorization and privacy verification

| Scenario | Verified result |
|---|---|
| Anonymous BFF/API access | 401; browser redirects to `/login?next=%2Fdashboard` |
| Valid customer JWT | Own data returned and rendered |
| Invalid token | 401; no customer records displayed |
| Expired signed token | 401; no customer records displayed |
| Technician-only account | 403; no customer dashboard data |
| Admin-only account | 403; no inherited customer access |
| Mixed customer+admin/technician grants | 403 for this workspace |
| Suspended/disabled/pending account | Backend denies access |
| Missing customer profile | Backend denies access |
| Cross-customer access | Distinct records; browser-supplied customer ID ignored for ownership |
| Sensitive summary fields | No user IDs, auth issuer/subject, address/coordinates, phone, serial number or tokens |
| Dashboard return after login | Narrow allowlisted dashboard paths supported |
| Unsafe return destination | Protocol-relative and traversal destinations rejected; existing privileged-role redirects preserved |
| Database failure | Error, not fabricated zeroes or success |

The browser integration uses **real Next BFF → FastAPI → disposable PostgreSQL**, real application authorization and real RSA JWT signature/expiry validation. Test-only `backend/tests/support/phase4_server.py` substitutes an ephemeral offline signing-key resolver for remote JWKS lookup; it does not replace `get_current_identity`, signature verification, role lookup or ownership logic. Its explicit environment/Unix-socket/test-database guards reject non-disposable execution. Production application entry points never import this harness.

Synthetic users/records exist only in the isolated automated-test database. Ephemeral signing keys/tokens are not checked into the repository; the token fixture file is outside the repository with mode 0600. Browser tests install the existing Secure/HttpOnly cookie through browser context APIs. No tokens are placed in localStorage, public props, application copy or evidence logs. No production customer data or external auth provider was used or modified.

The customer workspace refreshes authorization on navigation/focus and clears old displayed data while loading/retrying. Existing CSRF, same-origin validation, secure cookie settings, token forwarding and backend bearer verification were not weakened.

## 6. Design, responsive UX, accessibility and language readiness

- Inherits Phase 2 semantic navy/indigo/lavender/amber/teal/neutral tokens, shared Button/Brand components, existing shell layout, Motion entrance and drawer focus trap.
- Mobile compact header and dismissible focus-managed navigation; desktop sidebar with readable bounded content.
- No active real-dashboard links to the legacy sample profile/address/activity or simulated-payment screens.
- Honest loading skeletons, empty states, denied-access/error copy and retry action; no animated fake counts or sample customer records in production components.
- Semantic landmarks, headings, labeled sections, lists and account definition list; visible focus, touch-sized actions and reduced-motion behavior.
- Seven viewport widths tested: **320, 360, 390, 430, 768, 1024, 1440px**. Runtime errors, horizontal overflow and automated axe WCAG A/AA scans checked on the actual populated API-backed overview at each width.
- Mobile and desktop screenshots visually inspected. Physical Android, screen-reader hardware, Safari/Firefox and field performance not certified.
- Source copy and quick-action content centralized in `customer-copy.ts` for future localization; no Phase 50 system introduced. Existing model has no general customer language-preference API/field to overwrite, and this phase writes no preferences. Flexible wrapping and responsive grids accommodate longer labels; no Hindi/Marathi translation-completeness claim.
- The `as_of` date reuses existing Asia/Kolkata service-date semantics, avoiding server/client timezone hydration disagreement. Captures taken after 18:30 UTC on November 30 show December 1 service date; this is intentional timezone behavior, not fabricated date data.
- Private dashboard layout marked `noindex, nofollow`.

## 7. Files created, modified and deleted

### Existing files modified (11, relative to the Phase 4 baseline)

1. `backend/app/api/v1/__init__.py` — register the customer summary router.
2. `frontend/app/dashboard/layout.tsx` — real workspace dispatch, truthful metadata and robots policy.
3. `frontend/features/dashboard/components/DashboardOverview.tsx` — replace demo overview with actual account/records and functional navigation.
4. `frontend/features/dashboard/components/DashboardShell.tsx` — reuse the existing frame for a real customer navigation mode without demo identity/copy; preserve legacy shell mode.
5. `frontend/app/login/page.tsx` — extend existing narrow customer return policy to implemented dashboard routes, preserving technician/admin redirects.
6. `frontend/app/globals.css` — scoped premium customer-home card/hero/focus/responsive/reduced-motion styling.
7. `frontend/e2e/dashboard.spec.ts` — replace obsolete root-demo expectations with real overview/data-separation assertions; retain legacy edit/validation/navigation/viewport assertions.
8. `frontend/e2e/phase16-media.spec.ts` — explicitly authorize the isolated test workspace while retaining existing media tests.
9. `frontend/e2e/phase18-design.spec.ts` — explicitly authorize the isolated test workspace while retaining shared accessibility, focus and notification assertions.
10. `frontend/e2e/phase3-services.spec.ts` — account for the now-protected dashboard in isolated login tests; add dashboard return and unsafe traversal cases without removing existing service assertions.

11. `frontend/features/services/components/ServiceCatalog.tsx` — minimal compatibility fix for an initial URL-restoration/search-input race discovered during final regression; input is disabled until restored and requests wait for restored state. No catalog data or API semantics changed.

### New source/test files

- `backend/app/api/v1/customer_dashboard.py` — authenticated read-only endpoint.
- `backend/app/schemas/customer_dashboard.py` — minimal typed response and preview bounds.
- `backend/app/services/customer_dashboard.py` — owner-scoped bounded projections over existing models.
- `backend/tests/test_customer_dashboard.py` — 15 backend cases, including role combinations, isolation, archive handling, database failure and query bound.
- `backend/tests/support/__init__.py`, `customer_dashboard_fixtures.py`, `phase4_server.py` — isolated automated-test records and guarded real integration server.
- `frontend/lib/api/customer-dashboard.ts` — existing API client reuse plus response boundary validation/types.
- `frontend/features/dashboard/components/CustomerWorkspace.tsx` — real authorization/loading/error context and legacy isolation dispatch.
- `frontend/features/dashboard/data/customer-copy.ts` — localization-ready source copy/actions.
- `frontend/app/dashboard/account/page.tsx` — real account view and existing password recovery destination.
- `frontend/app/dashboard/history/page.tsx` — actual recent records with links to existing full sources.
- `frontend/e2e/fixtures/customer-dashboard.ts` — explicit isolated fixture for unrelated legacy/component regressions.
- `frontend/e2e/phase4-dashboard.spec.ts` — 15 browser cases, primarily unintercepted real local integration.
- This report and `docs/phase4-evidence/` screenshots, final test/build logs and results JSON.

**Deleted files: NONE.** No dependencies, migration revisions, service-catalog data, public homepage components, technician dashboard or production infrastructure changed in Phase 4.

## 8. Exact final verification results

| Final check | Passed | Failed | Skipped | Notes |
|---|---:|---:|---:|---|
| Full backend pytest | **416** | **0** | **0** | 64.79s; includes real PostgreSQL migrations/readiness/backup-restore |
| Frontend API/auth/BFF Node suite | **84** | **0** | **0** | 1.707s |
| Complete Playwright suite | **291** | **0** | **0** | 5.4m; production Next server; real catalog/dashboard flags enabled |
| ESLint | PASS | — | — | Final source |
| Strict TypeScript | PASS | — | — | `tsc --noEmit` |
| Production Next build | PASS | — | — | Includes new account/history pages |
| Backend Ruff | PASS | — | — | Project-local configured lint rules |
| Python compileall | PASS | — | — | Application and tests |
| pip check | PASS | — | — | No broken requirements |
| Alembic heads | PASS | — | — | Existing single head `0018_operations_boolean_default` |
| Git whitespace | PASS | — | — | `git diff --check` |

One existing Starlette/httpx deprecation warning remains in backend tests. No dependency upgraded or warning hidden to produce a pass. No Python mypy/pyright configuration was found; therefore no separate static Python type-checker pass is claimed. New production Python functions and response contracts are annotated and validated through lint/compilation/runtime tests.

Representative executed commands (local disposable infrastructure only):

```sh
# From repository root; PG root is the existing private /tmp test cluster.
ROOT=$(cat /tmp/fixnear-phase1-pg-root)
FIXNEAR_TEST_PG_BIN="$PWD/.venv/lib/python3.11/site-packages/pgserver/pginstall/bin" \
FIXNEAR_TEST_POSTGRES_URL="postgresql+psycopg:///fixnear_test_phase4?host=$ROOT/socket&port=55432" \
  .venv/bin/python -m pytest -q backend/tests
.venv/bin/ruff check backend
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pip check
.venv/bin/python -m alembic -c backend/alembic.ini heads

# From frontend/
npm run lint
npm run typecheck
npm run test:api
FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000 NEXT_TELEMETRY_DISABLED=1 npm run build
LD_LIBRARY_PATH=/tmp/al2023/lib \
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium \
PLAYWRIGHT_CHROMIUM_ARGS='--no-sandbox --disable-dev-shm-usage --use-gl=angle --use-angle=swiftshader' \
FIXNEAR_E2E_REAL_CATALOG=1 FIXNEAR_E2E_REAL_DASHBOARD=1 \
FIXNEAR_PHASE4_TOKEN_FILE=/tmp/fixnear-phase4/tokens.json FIXNEAR_PHASE4_SCREENSHOTS=1 \
  npm run test:e2e -- --workers=2
```

Integration setup: migrated disposable Unix-socket PostgreSQL; explicitly enabled `APP_ENV=test FIXNEAR_PHASE4_ISOLATED=1`; test-only Uvicorn entry `tests.support.phase4_server:app` with local TLS; Next production BFF upstream `https://localhost:8444` and the local test CA in `NODE_EXTRA_CA_CERTS`. These settings and ephemeral token fixtures are local verification setup, not production deployment configuration. Standard backend entry remains unchanged.

The complete regression suite includes Phase 2 homepage, Phase 3 guides/search/booking handoff, existing auth/BFF controls, linked customer features and preserved legacy/technician tests. Passing legacy tests are regression evidence only, not roadmap completion claims for those demo systems.

Earlier verification failures were not hidden: fixed secure-cookie fixture installation and the test resolver hookup, preserved legacy context across soft navigation without contaminating the real overview, and corrected an exact-name locator to account for descriptive card link text. An initial backend run skipped backup/restore because its binary-directory variable was omitted; final full run supplied the guarded local tools and skipped nothing. A long earlier backend tool call timed out, but its completed log was inspected rather than blindly duplicating a running process. A subsequent full run found one intermittent Phase 3 search failure (290 passed): initial URL restoration could overwrite input typed before effects completed. The minimal catalog compatibility fix waits for restoration before enabling input/issuing search. The unchanged failing test then passed 10 consecutive repetitions, and the complete suite passed 291/291 on the latest build. The stat cards also use semantic list markup. Final complete backend and browser runs both completed with zero failures/skips.

## 9. Evidence

All required widths captured from the real local BFF/database flow using **explicit synthetic isolated test accounts**, not production customer data or production fallback records:

- `docs/phase4-evidence/dashboard-320.png`
- `docs/phase4-evidence/dashboard-360.png`
- `docs/phase4-evidence/dashboard-390.png`
- `docs/phase4-evidence/dashboard-430.png`
- `docs/phase4-evidence/dashboard-768.png`
- `docs/phase4-evidence/dashboard-1024.png`
- `docs/phase4-evidence/dashboard-1440.png`

Durable exact command outputs: `backend-tests.txt`, `frontend-api-tests.txt`, `browser-tests.txt`, `production-build.txt`; machine-readable `results.json` in the same directory. No JWTs, cookies or production personal data are included in evidence.

## 10. Known limitations and explicitly unverified integrations

- **External identity provider / production login, remote JWKS rotation, email delivery and password recovery delivery: UNVERIFIED.** Local tests use ephemeral signed JWTs and an offline test key resolver, not a live provider. The existing real auth routes remain unchanged except safe customer navigation policy. No fake successful login/recovery is implemented in production code.
- **Physical Android devices: NOT TESTED.** Chromium viewport/reduced-motion/axe checks passed at all required widths; this is not hardware, browser-vendor or assistive-technology certification.
- Account overview is read-only; profile editing and language preference management are not available because no supporting general customer mutation/preferences API was found. There is no pretend save control. Full multilingual architecture remains Phase 50.
- Summary lists are intentionally bounded previews. Full existing booking, HomePassport and warranty pages remain the source for the complete record sets. The new service-history page clearly states its recent-record limits and links those sources.
- Legacy `/dashboard/profile`, `/dashboard/addresses`, `/dashboard/activity` and the existing simulated-payment area remain preserved, explicit demo/legacy functionality outside the real Phase 4 navigation. They are not certified production account settings, records or later-roadmap products. Directly opening them does not provide access to actual customer data; the real workspace does not consume their values. Their session context is instantiated only after a legacy route is visited.
- The dashboard enforces customer-only workspace access even for explicitly mixed-role accounts. This intentional strict policy does not rewrite existing unrelated multi-role APIs.
- No real bookings, charges, warranties or invoices were generated against production. Browser fixtures do not certify actual technician assignment, full booking lifecycle, PriceLock operations, payments, real-time notifications, tracking or later phases.
- No new invoice/receipt provider, currency totals, appointment availability, technician ratings, AI diagnostic system or address/location display introduced.
- No deployment, hosted CI run or production-readiness claim.

## 11. Preservation and final Git state

Final branch and HEAD are unchanged. All **489 initial files remain present**. SHA256 comparison identifies only the eleven intentional existing-file modifications listed above; all other initial files, including prior verification reports/screenshots, homepage source (except the documented catalog race fix), original backend foundation changes, schemas and migration revisions, remain byte-identical. New Phase 4 source/tests/evidence/report are additive. No unrelated user changes were discarded.

**No commit, push, deployment, merge, branch reset/switch, production database operation, dependency upgrade, live credential or Phase 5 work occurred.**
