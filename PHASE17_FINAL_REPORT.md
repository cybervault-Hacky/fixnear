# Phase17 — Marketplace Operations

**Status: PARTIALLY COMPLETE**\
Validation date: 2026-11-28 (UTC). Implemented directly in the working tree; not deployed.

- Branch: `arena/ba4a3330-fixnear`
- HEAD/base: `b34d9c9bbbf8acccf499d792960f70fd435cd10d`
- No staging, commits, pushes, branch switches, resets, cleaning, stashing, or deployment performed.
- Phases13–16 remain **PARTIALLY COMPLETE**. This work does not certify those phases as complete.

## 1. Delivered work and reused foundations

### Admin operations dashboard

New `/admin/operations` route within the existing responsive AdminShell, linked from its navigation and overview. Uses persisted API results, not demonstration counts. Overview, bookings, coverage, and quality tabs include loading/error/empty states, filter submission, bounded pagination, and links into existing operational workspaces.

Overview counts booking lifecycle states, unassigned requests, pending technician applications, approved active technicians, support queues, warranty queues, published rating samples, and recent persisted operations activity. No revenue, earnings, synthetic activity, or computed performance score is invented.

**Scope matters:** booking metrics use booking creation dates, with Asia/Kolkata inclusive input dates converted to half-open UTC bounds. Default is the last 30 calendar days; maximum span is 367 inclusive days. Technician/warranty queues are global current counts. Support is global current queue unless a category is selected, then only tickets linked to those bookings. Activity uses event creation dates; category filtering includes booking-entity events only. The API and UI disclose these differences. Quality tab is all-time and ignores dashboard date/category filters.

### Booking operations and assignment

Reuses existing private booking detail, ordered booking history, PriceLock quote/approval gates, cancellation, escalation, visit/ETA, and Phase16 authorized evidence components. Adds private operational notes, support linkage/escalation, status-only location-sharing information, and manual refund preparation on the admin detail page.

New booking search supports escaped free text (ID, service title, locality), lifecycle status, category, technician, unassigned flag, creation-date range, and stable pagination. List responses omit precise addresses. Existing authorized detail remains the place for sensitive booking information.

Assignments/reassignments now require meaningful reasons. They retain historical events, record a private operations audit reason, notify the removed technician through the existing pipeline, and do not erase earlier assignment history. Existing assigned-technician accept/decline flow and idempotency remain in use.

Eligibility requires an active account, approved technician profile, active service/category skill, and active matching coverage. Candidate listing, assignment, and acceptance enforce declared recurring preference windows when configured and reject overlapping nonterminal bookings, comparing UTC instants even across different named timezones. Missing preferences are **unknown**, not confirmed availability. Technician acceptance remains required. New checks do not bypass customer quote approval or disclose precise addresses to unrelated technicians.

### Technician review and coverage

Reuses the existing admin technician queue/dossier, approval/rejection history, reasoned account suspension/reactivation, authorization, and final-active-admin protection. Technician onboarding now displays the most recent review feedback for correction/resubmission. Verification is explicitly not government certification. No new identity-document requirement was added; technicians cannot self-approve.

Coverage has a persisted `is_active` flag, retained through owner edits and applied to discovery and assignment eligibility. New admin coverage listing and reasoned, confirmed activation/deactivation are audited and idempotent. Existing owner coverage editor retains validation of locality/address fields, coordinate pairing/ranges, and recurring configuration. Centers are labeled approximate, not polygon boundaries or live technician locations.

**UI limit:** admin can inspect coverage and change activation, but this iteration does not add a full admin geometry/address editing form. Full coverage field editing remains with the existing technician-owned editor. New technician/quality links generally open the existing management workspace rather than a selected-record deep link.

### Support, disputes, cancellation and notes

Reuses structured customer support tickets, booking links, ticket assignment/status/escalation/events/messages, internal staff notes, cancellation actor/reason/history, and review moderation. Booking escalation creates a persisted support ticket, privately stores the operational reason, and emits a safe generic customer notification. Duplicate open escalated tickets are rejected under the booking mutation lock.

Resolving/closing a support ticket requires a meaningful reason. It is saved as a **customer-visible** support message and audited; the admin UI labels that visibility. Internal booking/support notes and privileged audit reasons remain private. Staff support replies now create an operations audit event, enabling safe notification integration. Disputes use existing support categories and escalation, not a separate adjudication/financial settlement engine.

### Refund review preparation only

New `RefundReviewRequest` persists the requesting admin, booking, reason, optional simulation reference/illustrative amount, review state, decision reason, reviewer and timestamps.

- Allowed states: `requested`, `under_review`, `rejected` only.
- Requested can move to under review or rejected; under review can be rejected. Same-state/terminal changes are blocked.
- At most one open requested/under-review record per booking (service check plus partial unique database index).
- No real payment record is established by this repository's simulated payment foundation. Without a reference, amount must be null and is explicitly unverified.
- An optional existing `verified_success_simulation` attempt must belong to the same booking/customer; amount must be positive and no greater than that persisted simulation amount. This is labeled `simulation_only_not_money_paid`, never money actually paid.
- UI intentionally offers amount-unverified manual requests only; optional simulation linkage is API-only.
- Responses contain `financial_execution: false`. There is no approved/processed/completed refund state, provider call, ledger posting, money transfer, or actual-refund claim.
- Phase13 payment/ledger implementation files were not changed. Existing simulated models are read only to validate illustrative references.

### Explainable quality indicators

Per-technician all-time completed/cancelled booking counts, published review count, published rating average only with at least **3** samples, and raw support ticket count. Separate correlated aggregates avoid joined-row multiplication. Hidden reviews do not contribute. UI displays insufficient data instead of a made-up rating. Attribution is the booking's **current assigned technician**, not historical fault allocation. Complaints are not findings; no AI score or automatic disciplinary action exists.

### Notifications

Extends the existing persisted in-app notification/delivery foundation to support an operations-audit source, with source XOR constraint, recipient/source deduplication, preferences, pending delivery records and static safe text. Booking assignment/cancellation notifications continue using booking events. Support updates/escalation and refund review decisions use operations events. Internal reasons are not copied into customer notifications. No external email/SMS/push provider was added or called; no production delivery/SLA claim is made. Technician review feedback is available in onboarding, not a newly guaranteed external delivery channel.

## 2. New API surface

All below are under `/api/v1/admin/marketplace`, require a current server-authorized admin, and use the existing authenticated backend/BFF foundation.

| Method | Path                                        | Purpose                                                                   |
| ------ | ------------------------------------------- | ------------------------------------------------------------------------- |
| GET    | `/overview`                                 | Persisted scoped counts, samples, activity and pagination                 |
| GET    | `/bookings`                                 | Search/filter/paginate operational booking queue                          |
| GET    | `/bookings/{booking_id}`                    | Private notes/support/refund/cancellation detail and location status only |
| POST   | `/bookings/{booking_id}/notes`              | Private operational note                                                  |
| POST   | `/bookings/{booking_id}/support-escalation` | Reasoned linked support escalation                                        |
| POST   | `/bookings/{booking_id}/refund-requests`    | Manual, non-financial refund preparation                                  |
| POST   | `/refund-requests/{request_id}/review`      | Under-review/rejected decision only                                       |
| GET    | `/quality`                                  | All-time explainable raw technician indicators                            |
| GET    | `/coverage`                                 | Persisted coverage, optional technician filter                            |
| POST   | `/coverage/{area_id}/status`                | Reasoned coverage activation/deactivation                                 |

All new POST routes require UUID `Idempotency-Key`; target and normalized payload are fingerprinted, persisted and committed with mutation/audit side effects through existing `execute_idempotent`. Matching replay does not duplicate writes; mismatched payload reuse conflicts. Mutation bodies reject extra fields, strip surrounding whitespace, and require reasons of 10–1000 characters. Pagination limit is 1–100 and offset 0–100000. Strict amount/boolean and UUID/date validation is applied. Collection/search reads use the existing admin-search limiter; every API request is covered by the existing global/network limiter. No separate distributed mutation rate-limit guarantee was introduced.

Existing booking assignment schema is tightened to require a reason (clients omitting it must update). Existing support status schema accepts a reason and requires it for resolved/closed. Existing technician onboarding response adds `latest_review_note`; coverage payload/response adds `is_active` defaulting true.

## 3. Models, migration and rollout safety

New files: `backend/app/models/marketplace.py`, `backend/app/services/marketplace.py`, `backend/app/services/marketplace_notifications.py`, `backend/app/api/v1/marketplace.py`, and `backend/migrations/versions/0017_marketplace_operations.py`.

Migration `0017_marketplace_operations` follows `0016_private_media` and:

1. Adds coverage activation with existing coverage active by default.
2. Creates refund-review table, checks, foreign keys, lookup indexes and unique open-booking partial index.
3. Makes notification booking source nullable and adds restricted operations-audit FK, unique recipient/source constraint and exactly-one-source check.

SQLite upgrade/downgrade/reupgrade tests preserve existing accounts, profiles, documents and coverage; foreign keys and the new notification source are checked. Runtime downgrade **refuses** while operational notifications or refund-review history exist; it never silently deletes that history. Export/retention and operator review are necessary before a populated rollback. The test removes only its own fixture history to demonstrate an otherwise safe rollback/reupgrade.

PostgreSQL upgrade and Phase17 downgrade SQL generation passed. **No live PostgreSQL server/concurrency run was performed.** Row locking, concurrent assignment contention, deadlocks, and partial-index behavior are not production-proven here. SQLite tests and generated PostgreSQL SQL are not substitutes for runtime PostgreSQL validation. Offline SQL generation cannot execute the populated-data refusal checks; operators must not treat generated downgrade SQL as an automatically safe populated rollback.

Rollout requires an operator-managed database backup, review/application of the existing migration chain through 0017, configured backend database/authentication, and the existing frontend server-only API/session/host configuration. No production database was connected or modified. Build validation required the documented `FIXNEAR_ALLOWED_HOSTS`; the initial build without it failed closed, then passed with an explicit local/preview allowlist.

## 4. Security and preservation

- Reuses Phase11 authorization/rate-limiting and Phase12 server-managed authentication; does not replace them.
- Backend admin checks are mandatory; UI visibility is not the authorization boundary. Customer/technician attempts are denied in new tests.
- Existing BFF applies same-origin/CSRF validation and server session credentials. Added tests check marketplace CSRF rejection, idempotency forwarding, and rejection of client-supplied bearer credentials.
- Sensitive new actions require reasons, transactional audits and explicit UI confirmation. Existing transition guards, last-active-admin protection and private-media authorization remain.
- No public internal-note serialization, exact coordinates/trails in operations detail, or newly public identity/attachment URLs.
- Phase14 sharing implementation was not redesigned. The new admin endpoint reads effective sharing state only.
- Preserved all 41 initial modified/untracked baseline files: 34 byte-identical, 7 intentionally extended integration/test files, none missing. `PHASE16_FINAL_REPORT.md` is byte-identical. Other Phase16 media files remain present.
- No existing tests were deleted or weakened to hide failures. Browser fixture extensions cover the new admin operations/evidence requests and the now-required assignment label; unresolved earlier failure scenarios are reported below.
- No staged changes; final working tree intentionally includes both pre-existing Phase16 and new Phase17 changes.

## 5. Validation evidence

Commands were run with backend cwd `backend` (its Ruff configuration/import roots matter) and frontend cwd `frontend`. Python environment: `/tmp/fixnear-venv`. Chromium 158 extracted from temporary `@sparticuz/chromium`; required `LD_LIBRARY_PATH=/tmp/al2023/lib` and sandbox/software-renderer launch flags. These dependencies/artifacts were kept outside Git.

| Check                                                                   | Result                                                         |
| ----------------------------------------------------------------------- | -------------------------------------------------------------- |
| Full backend `TZ=UTC pytest -q`                                         | **310 passed**, 1 Starlette/httpx deprecation warning; 105.17s |
| Full backend `TZ=Asia/Kolkata pytest -q`                                | **310 passed**, same warning; 116.80s                          |
| New marketplace module                                                  | **41 passed**; included in both full runs                      |
| Migration module, focused final run                                     | **6 passed**, 1 warning; 10.74s                                |
| Backend `ruff check .`                                                  | PASS from backend cwd                                          |
| Backend `python -m compileall -q app migrations tests`                  | PASS                                                           |
| Frontend API `TZ=UTC npm run test:api`                                  | **71 passed**, 0 failed, 0 skipped                             |
| Frontend API `TZ=Asia/Kolkata npm run test:api`                         | **71 passed**, 0 failed, 0 skipped                             |
| TypeScript `npm run typecheck`                                          | PASS                                                           |
| ESLint `npm run lint`                                                   | PASS                                                           |
| Prettier `npm run format:check`                                         | PASS                                                           |
| Production `npm run build` with explicit host allowlist                 | PASS, includes `/admin/operations`                             |
| PostgreSQL Alembic upgrade head `--sql`                                 | PASS, offline only                                             |
| PostgreSQL Alembic 0017→0016 downgrade `--sql`                          | PASS, offline only                                             |
| New marketplace Chromium tests, UTC                                     | **5 passed**                                                   |
| Marketplace + preserved media Chromium, Asia/Kolkata, production server | **9 passed** (5 marketplace + 4 media), 15.3s                  |
| Full Chromium regression, UTC                                           | **208 passed, 7 failed**, 5.8m; no deleted/skipped failures    |
| `git diff --check`                                                      | PASS                                                           |

The final backend UTC+IST command exceeded its tool's 180-second response window while the IST subprocess continued. Both completed logs were subsequently inspected and showed the exact final **310 passed** results above; no unchanged duplicate suite was launched.

An extra `ruff check backend` from repository root reported import-order errors because first-party import resolution differs from the backend-cwd configuration. No unrelated imports were rewritten to silence that alternate invocation. The repository's backend-cwd `ruff check .` passed before and after final validation.

### Full-browser failures, retained transparently

These are the same seven scenarios recorded as failing before Phase17 (prior Phase16 full run: 203 passed / 7 failed; five new passing tests bring this run to 208 / 7):

1. Manual location discovery: test asks for `Find eligible technicians`, UI says `Find service areas` (later result/map assertions were not reached).
2. Granted geolocation: same outdated search-button selector.
3. Unavailable geolocation: same outdated search-button selector.
4. Customer booking/cancellation: strict unexpected-request audit lacks the existing customer `technician-location` fixture.
5. Quote rejection/revision/approval: strict audit lacks existing customer/technician location-sharing fixtures.
6. Technician acceptance/ETA/inspection: strict audit lacks existing technician `location-sharing` fixture.
7. Admin assignment/visit/history: detail heading not reached after Review booking navigation; previous booking-list snapshot remained. Root cause is not asserted fixed.

The new marketplace browser tests exercise 390px/1440px layouts, persisted API counts and empty/sample states, filter request parameters/detail links, reason+confirmation coverage mutation with CSRF/idempotency headers, and forbidden response without fabricated metrics. They use intercepted API fixtures, **not** an end-to-end live authenticated PostgreSQL backend. Existing media browser tests still pass. Browser coverage does not exhaustively exercise every new booking note/refund/support UI action.

### Log locations (ephemeral, not committed artifacts)

- `/tmp/phase17-final-utc.log`, `/tmp/phase17-final-ist.log`
- `/tmp/phase17-market-final.log`, `/tmp/phase17-migration-final.log`
- `/tmp/phase17-api-utc-final.log`, `/tmp/phase17-api-ist.log`
- `/tmp/phase17-prettier.log`, `/tmp/phase17-build.log`
- `/tmp/phase17-browser-full.log`, `/tmp/phase17-browser-new2.log`, `/tmp/phase17-browser-ist.log`
- `/tmp/phase17-postgres-up.sql`, `/tmp/phase17-postgres-down.sql` and corresponding `.log` files
- Baseline preservation: `/tmp/phase17-preserved/initial.json`, `/tmp/phase17-preserved/status.txt`

## 6. Remaining limits / completion blockers

1. Seven retained full-browser regression failures above prevent a clean full-browser claim.
2. Runtime PostgreSQL migration/concurrency, lock-contention and retry validation remain unperformed. Do this before production readiness claims.
3. Admin full coverage-field/geometry editing is not implemented in the new operations tab; owner editor plus admin activation is the delivered scope.
4. Refund preparation is intentionally non-financial; no actual paid amount/provider/refund execution exists. Simulation-linked amounts are illustrative API-only.
5. Internal detail lists are bounded to the latest 100 records; full audit/history remains in existing workspaces. No dedicated paginated refund-review queue or complete dispute-adjudication engine was added.
6. Quality is all-time/current-assignee raw evidence, not historical responsibility analysis; no minimum-booking confidence model, date-filtered quality cohort, automated score or automatic discipline is claimed.
7. In-app delivery foundation is reused, not a verified production worker/SLA or external-channel delivery rollout. This environment has no configured live auth/backend/production deployment verification.
8. Previous Phase13–16 financial, location, delivery and private-media infrastructure limitations remain as documented. Existing unrelated Phase16/seed limitations are not reclassified as fixed.

**Conclusion:** substantial persisted marketplace operations are implemented and covered by backend/API/targeted browser checks, but Phase17 remains **PARTIALLY COMPLETE**, not production certified.

## 7. Final full working-tree status

The following inventory intentionally includes preserved pre-existing Phase16 work as well as Phase17 work. No staged files.

```text
 M .env.example
 M .gitignore
 M README.md
 M backend/app/api/v1/__init__.py
 M backend/app/api/v1/support.py
 M backend/app/core/config.py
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
 M backend/app/services/notifications.py
 M backend/app/services/operations_audit.py
 M backend/app/services/support.py
 M backend/app/services/technician_discovery.py
 M backend/app/services/technician_management.py
 M backend/migrations/README.md
 M backend/requirements.txt
 M backend/tests/test_booking_management.py
 M backend/tests/test_database_migrations.py
 M backend/tests/test_homepassport.py
 M backend/tests/test_operations.py
 M frontend/.env.example
 M frontend/app/api/backend/[...path]/route.ts
 M frontend/e2e/phase8-bookings.spec.ts
 M frontend/features/admin/components/AdminOverviewPage.tsx
 M frontend/features/admin/components/AdminShell.tsx
 M frontend/features/bookings/components/AdminBookingDetailPage.tsx
 M frontend/features/bookings/components/CustomerBookingDetailPage.tsx
 M frontend/features/bookings/components/TechnicianBookingDetailPage.tsx
 M frontend/features/homepassport/components/AdminHomePassportPage.tsx
 M frontend/features/homepassport/components/ApplianceDetailPage.tsx
 M frontend/features/homepassport/components/DocumentsPage.tsx
 M frontend/features/support/components/AdminSupportDeskPage.tsx
 M frontend/features/technician/components/TechnicianApiManagementPage.tsx
 M frontend/lib/api/client.ts
 M frontend/lib/api/homepassport.ts
 M frontend/lib/api/support.ts
 M frontend/lib/api/technician-management.ts
 M frontend/tests/backend-api.test.mjs
?? PHASE16_FINAL_REPORT.md
?? PHASE17_FINAL_REPORT.md
?? backend/app/api/v1/marketplace.py
?? backend/app/api/v1/media.py
?? backend/app/models/marketplace.py
?? backend/app/models/media.py
?? backend/app/services/marketplace.py
?? backend/app/services/marketplace_notifications.py
?? backend/app/services/media_providers.py
?? backend/app/services/media_validation.py
?? backend/app/services/private_media.py
?? backend/migrations/versions/0016_private_media.py
?? backend/migrations/versions/0017_marketplace_operations.py
?? backend/tests/test_booking_media.py
?? backend/tests/test_marketplace.py
?? backend/tests/test_private_media.py
?? docs/PRIVATE_MEDIA.md
?? frontend/app/admin/operations/page.tsx
?? frontend/e2e/phase16-media.spec.ts
?? frontend/e2e/phase17-marketplace.spec.ts
?? frontend/features/admin/components/MarketplaceOperationsPage.tsx
?? frontend/features/bookings/components/BookingMedia.tsx
?? frontend/features/bookings/components/BookingOperationsTools.tsx
?? frontend/lib/api/media.ts
```
