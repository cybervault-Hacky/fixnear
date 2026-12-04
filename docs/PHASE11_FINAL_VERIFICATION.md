# Phase 11 — Real-Time Booking Status & Notifications

**Date:** 2026-12-02  
**Result:** **COMPLETED — required local implementation and acceptance**  
**Branch:** `arena/d7c2af62-fixnear`  
**HEAD:** `c851a028e9494d48c60a2db042f7a7f58f5e484f` (unchanged; no commit, push or deployment)

This is local verification, **not production rollout or external-provider certification**. Email, SMS and push remain disabled/unverified. **Phase 6 remains PARTIALLY COMPLETED** until real provider acceptance passes. Phase 12 was not started.

## 1. Scope and preservation

Inspected the branch, HEAD, dirty worktree, Phase 10 report, booking transitions/matching/events, notification models/services/outbox, authorization/session revocation, BFF, existing notification UI and regression harnesses before editing. Reused the existing modules and migrations rather than replacing them.

The initial patch/status/docs snapshot is under `/tmp/fixnear-phase11/`. All **305 existing documentation/evidence files**, including the Phase 10 report and historical closure evidence, were restored and verified byte-for-byte after tests regenerated legacy screenshots/JSON. Their hashes are in `phase11-evidence/preserved-documents.json`; this run's regenerated legacy artifacts are retained separately in `phase11-evidence/regenerated-legacy/`. No earlier phase's report was rewritten to claim Phase 11 results.

No `.env`/`.env.local`, live provider credentials, production data, dependency additions, new schema migration, commit, push or deployment was used. Dedicated disposable databases and offline signed test identities were used throughout.

## 2. Implementation

### Durable events, notifications and recovery

- Reused persisted `BookingEvent`, `InAppNotification`, category preferences and `NotificationDelivery` outbox records in the existing transaction. The notification/outbox is not a transient browser message.
- Extended static, server-controlled booking notifications to matching starts/invitations, no-candidate results, expired/declined invitations, acceptance, withdrawn invitation recipients and reopened operational review.
- Retained lifecycle coverage for request creation, assignment/reassignment/removal, preparation, inspection, progress, genuine manual visit status/ETA, rescheduling, cancellation, completion and customer confirmation/issues, plus quote and existing operational announcements.
- Added active-admin fanout for supported booking events. Admin actors do not receive self-notifications. Completion keeps the established customer `booking.completed` review prompt; `booking.completion.submitted` alerts administrators instead of duplicating the customer's prompt. Generic status events do not create duplicate notification rows.
- Invitation recipients get only static status copy and a job-request-list link, never a customer address or unauthorized booking-detail link. Losing technicians retain no booking-detail access.
- Replays check the same event/recipient pair before adding a notification; existing unique constraints remain the durable backstop. Existing booking locks, sequences and idempotency continue to serialize transitions. PostgreSQL tests exercise concurrent event replay under the booking lock, competing real in-app delivery claims and first preference creation.
- Preference creation locks the owning user row to serialize concurrent first writes. Mandatory security alerts cannot be disabled.

### Authenticated real-time transport

`GET /api/v1/notifications/stream` is an owner-scoped SSE invalidation stream, not a notification-text or location feed.

- Only a revision fingerprint is sent; no address, note, recipient identifier, booking identifier or notification body is streamed.
- Each connection starts with a fresh sync. Revision changes include owner notification state and authorized booking event sequences; admin scope is resolved from database roles.
- Four ticks, two seconds apart, bound each connection to approximately six seconds, below the existing ten-second BFF timeout. Unchanged snapshots emit heartbeats. Sessions are rechecked for active account, token expiration and durable revocation on every frame.
- The database transaction is rolled back between ticks, releasing the connection before sleep. A disconnected generator does not hold an idle database transaction.
- The BFF permits streaming only for the exact authenticated GET route and expected content type; it forwards a fixed safe header set, keeps TLS validation and existing CSRF rules, and combines request cancellation with its existing timeout. Tokens stay in HttpOnly cookies/server authorization headers, never URL parameters.
- The client refetches authoritative authorized APIs on connection/reconnection and invalidation, with a 15-second polling fallback, online/visibility recovery and cleanup. It does not depend on an event-ID cursor or assume commit order. Duplicate frames can cause a harmless refetch, not duplicate persisted records. Polling also bounds recovery from fingerprint collisions or a missed invalidation.

### UI and operational visibility

- Existing customer/technician notification center now updates automatically, retaining pagination, category filtering, read/unread/archive, mark-all-read, preferences, explicit refresh and success/error/empty/loading states.
- Added an admin notification center and navigation. Extended the safe action-link allowlist for admin booking details and technician job requests.
- Added unread inbox links to actual customer, technician and admin workspaces. Unavailable data is shown as “Open inbox”, not a fabricated zero.
- Customer, technician and admin booking detail/timeline views refresh without using draft-initialization effects. Background responses are fenced against inactive/stale booking refresh callbacks. Draft inputs are not reset by live updates.
- Accepted matching results stay visible instead of disappearing beneath an existing refresh control. The acceptance callback updates booking data without unmounting the matching panel or discarding drafts.
- Added headings to booking loading states after full-rule accessibility testing caught a transient heading omission during reload.
- Existing admin delivery monitoring/retry/attempt history now refreshes automatically. External channels are explicitly not enabled.

### Real in-app worker semantics

Added `python -m app.workers.in_app_notifications`, a bounded production-safe inbox outbox drain, separate from the existing dev/test-only simulation worker. It processes **only `in_app` records**, checks persisted inbox availability, and reuses lease fencing, attempt history, retry/backoff and recovery.

**In-app `delivered` means the committed inbox record is available. It does not mean a browser received a frame, a person saw/read it, or an external provider accepted anything.** The real local CLI verified 100 persisted inbox records. Tests verify unread state stays unread, replay does not add attempts and external-channel jobs remain untouched. Historical simulation tooling/tests remain explicitly simulations and were not promoted to production delivery.

Deployment/scheduling of this worker was not performed. Inbox records are readable independently of queue processing, as before.

## 3. Final executed verification

Exact commands, environment profiles and artifact paths: **[phase11-evidence/commands.md](phase11-evidence/commands.md)**.

| Gate | Final result | Status |
| --- | --- | --- |
| Full backend, including disposable PostgreSQL/migrations/backup-restore | **513 passed**, 0 failed, 0 skipped; one existing TestClient deprecation warning | VERIFIED |
| New Phase 11 backend cases included above | **10 passed**: eight notification/stream tests, two migrated PostgreSQL concurrency tests | VERIFIED |
| Frontend API/BFF | **101 passed**, 0 failed, 0 skipped | VERIFIED |
| TypeScript | `npm run typecheck`, exit 0 | VERIFIED |
| ESLint | `npm run lint`, exit 0 | VERIFIED |
| Next.js production build | Host-validated production build, exit 0 | VERIFIED |
| Ruff | All checks pass | VERIFIED |
| Python compilation | `compileall` for app, migrations and tests, exit 0 | VERIFIED |
| Python dependency consistency | `pip check`: no broken requirements | VERIFIED |
| npm all-dependency audit | 0 vulnerabilities | VERIFIED |
| npm production-dependency audit | 0 vulnerabilities | VERIFIED |
| Migration compatibility | Existing head `0022_booking_lifecycle`; fresh browser DB upgrades and full migrated-schema/backup tests pass; no Phase 11 DDL required | VERIFIED |
| Diff and preservation | `git diff --check`; original 305 docs/evidence hashes match | VERIFIED |

### Browser execution — every applicable case executed

| Final passing profile | Passed | Failed | Guarded skips |
| --- | ---: | ---: | ---: |
| Isolated general regression | 289 | 0 | 72 |
| Dashboard/technician real-local | 35 | 0 | 0 |
| Catalog/management real-local | 12 | 0 | 0 |
| Matching/HomePassport real-local | 10 | 0 | 0 |
| Private-media real-local | 4 | 0 | 0 |
| Provider-unconfigured auth | 3 | 0 | 0 |
| Phase 10 final-source lifecycle regression | 4 | 0 | 0 |
| Phase 11 real-local notifications | 5 | 0 | 0 |
| **Unique applicable cases** | **361** | **0** | **0 unexecuted** |

The 72 general-profile skips are **63 legacy opt-in cases + 4 Phase 10 + 5 Phase 11**. All 72 passed with their supported real-local profiles. There is one overlapping generic case in the 35-case profile, hence 362 raw passes across profiles correspond to **361 unique cases**, not 362. The general invocation itself did **not** return zero skips. `phase11-evidence/browser-coverage.json` records every identity and passing run and asserts complete coverage of those guards.

Phase 11's five browser tests use real application endpoints and persistence, not route interception: all three role inboxes, streamed bytes arriving before stream close, automatic notification creation visibility, persisted mark-read/reload, invitation privacy, live draft preservation and polling recovery when EventSource is unavailable. Widths: **320, 390, 768, 1440px**. They execute **17 full-rule axe analyses with zero violations**. The repeated Phase 10 suite executes **44 full-rule axe analyses**, also passing. No accessibility rules, TLS checks or assertion expectations were disabled.

## 4. Requirement disposition

`VERIFIED` below means implemented and supported by executed local tests; it does not imply a production rollout.

| Requirement | Disposition | Evidence / boundary |
| --- | --- | --- |
| Persistent role-appropriate booking lifecycle and matching notifications | VERIFIED | Extended transactional fanout; full backend/lifecycle/matching regression; real invitation/read-state browser checks |
| Customer preparation/progress/manual visit/reschedule/cancel/completion/confirmation/issues | VERIFIED | Existing real lifecycle event sources retained; full Phase 10 and backend lifecycle regressions rerun |
| Technician invitations, changes and existing operational announcements | VERIFIED | Safe list links; matching recipient/dedup test; real matching browser runs; marketplace notification regressions |
| Admin status/matching failure/exception visibility | VERIFIED | Static supported-event fanout, scoped admin inbox, existing escalation/operations screens and tests; self-notifications intentionally excluded |
| Admin delivery failure, attempt history and audited retry visibility | VERIFIED | Existing admin APIs/UI preserved, auto refresh added; delivery retry/backoff/recovery/authorization tests pass |
| Same-transaction events, notification records and outbox | VERIFIED | Existing rollback-after-notification tests plus persistence/replay tests pass; no ephemeral-only substitute |
| Duplicate/idempotent/concurrent processing | VERIFIED | Existing unique constraints/booking locks, migrated PostgreSQL replay/claim/preference races, full prior idempotency/lease tests |
| Reconnect/missed-event recovery and fallback | VERIFIED | Initial-sync/reconnect/fingerprint tests, real streaming browser reads, reconnect refetch and real polling-fallback browser test |
| Pagination/read/unread/archive/preferences | VERIFIED | Existing API/UI retained, full notifications regression and real persisted read-state/reload; security preference cannot be disabled |
| Ownership, assignment and admin authorization; no address/PII leakage | VERIFIED | Owner-scoped reads/updates, static invitation copy, losing-tech denial, stream privacy, disabled/expired/revoked identity tests; existing cross-role browser/API regressions pass |
| Loading/empty/error/reconnecting/success states and working controls | VERIFIED | Reused center controls; generic and real-role browser coverage; matching refresh regression fixed without removing assertions |
| Responsive and accessible UI | VERIFIED | Required four widths; full axe checks; no horizontal overflow in dedicated acceptance |
| Extensible categories/channels without invented external delivery | IMPLEMENTED / VERIFIED | Existing category preferences/channel schema retained; production-safe worker refuses external jobs; external adapters not activated |
| Actual live email/SMS/web/mobile push integration | BLOCKED | No configured/verified provider; explicitly not claimed or enabled; live credentials neither requested nor configured |
| Production ingress streaming, worker scheduling and production-scale load | UNVERIFIED | No deployment authorized; local trusted-TLS streaming verified, but actual hosting/proxy buffering/capacity and operational scheduling require deployment-specific acceptance |
| Phase 6 live-provider completion | BLOCKED | Remains PARTIALLY COMPLETED; local offline auth tests do not satisfy provider acceptance |

## 5. Findings resolved during verification

1. **Backend compatibility:** initial admin fanout and completion changes conflicted with existing escalation-preference and completion-source assertions. Resolved in application logic by suppressing admin actor self-notifications and retaining the established customer completion source, with the submitted event reserved for admin review. Existing assertions were not edited.
2. **Strict fixture request audits:** seven legacy booking scenarios rejected the newly introduced read-only SSE/count requests. Added explicit fixture handlers for precisely those GET routes, retaining their unexpected-request, security and clean-browser assertions. All eight booking fixture cases pass. New Phase 11 acceptance does not use these fixture handlers.
3. **Loading accessibility:** a lifecycle reload exposed a missing level-one heading in transient booking loading views. Added semantic loading-state headings; full axe checks then passed.
4. **Matching control removal:** automatic acceptance refresh removed the matching panel while the original refresh control was in use. Retained the accepted result and used a non-unmounting acceptance callback. The final matching suite passes on its original default test budget. An exploratory 120-second global-budget retry did not solve the issue and was not used for final acceptance.
5. **Harness isolation/trust:** corrected a root-vs-frontend invocation working directory and supplied the existing local CA to Node API-request contexts; used fresh DBs after exploratory runs to avoid leftover invitations. No TLS bypass or assertion relaxation was introduced.
6. **Concurrent regression rate budget:** running the generic public-catalog workload alongside real lifecycle tests exhausted the shared API's public-read limit, producing genuine 429 responses in four catalog scenarios. Did not relax rate limits. The final full generic run used its own fresh API profile without the competing lifecycle workload and passed **289/289 active cases**.

Initial unsuccessful attempts are not counted as passing. Durable passing logs are in `phase11-evidence/logs/`; raw traces and credential-bearing failure JSON remain private under `/tmp/fixnear-phase11/`.

## 6. Operational boundaries and next steps

- Before deployment, validate actual proxy SSE flushing/no buffering, ten-second BFF timeout compatibility, connection/rate budgets, database capacity, background-tab behavior and monitoring on the target infrastructure. Bounded SSE is deliberately not a claim of production-scale broadcast throughput.
- Schedule the real in-app worker with normal secret-managed database configuration and monitor attempts/leases/retry backlog. Do not enable the existing simulation worker in production.
- Add any future external provider through a real adapter with explicit configuration, verified acceptance, safe retry/idempotency and truthful provider delivery semantics. No external success claim can be inferred from the in-app record or a simulation.
- No GPS journey/automatic arrival or external delivery was fabricated. Manual visit updates remain manual.

**Conclusion:** Required local Phase 11 acceptance is complete, with prior phase regressions preserved and rerun. Production/provider boundaries above remain explicitly unverified or blocked; Phase 6 remains partially completed. No Phase 12 work, commit, push or deployment occurred.
