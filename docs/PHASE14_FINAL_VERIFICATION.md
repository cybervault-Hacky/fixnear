# Phase14 final verification — Calling, Communication & Customer-Technician Contact

## Outcome

**Local Phase14 acceptance: VERIFIED for the implemented in-app communication scope. Genuine calling: BLOCKED.** This is not a production/provider/deployment acceptance statement. Phase15 was not started. Phase6 remains PARTIALLY COMPLETED pending genuine provider acceptance; external MapTiler/routing acceptance remains BLOCKED.

Work stayed on `arena/d7c2af62-fixnear`, based on `c851a028e9494d48c60a2db042f7a7f58f5e484f`. No commit, push, deployment, `.env`/`.env.local`, or live provider credentials were requested/configured. Evidence timestamps come from the execution host and may differ from the conversation's supplied calendar date; measured commands/results below are authoritative, not a production date claim.

## Architecture inspected and reused

Reused the existing signed authentication/session validation, server-managed roles and technician approval, booking ownership/assignment/lifecycle and row locks, BFF allowlist/session/CSRF protections, operation-scoped idempotency, transactional notifications/outbox/preferences, audit records, supervised private-data expiry worker, Alembic and PostgreSQL test harness. No separate identity store, external chat backend or simulated calling adapter was introduced.

Primary additions: `backend/app/models/booking_communication.py`, `backend/app/api/v1/booking_communication.py`, migration `0025_booking_communication`, communication retention worker, participant conversation component/routes and restricted admin case page. Existing booking model/assignment epochs, API registration/BFF allowed paths, navigation and retention scheduler integrate them. The legacy technician booking detail now redacts customer phone numbers and no longer displays a direct personal-phone branch.

See [communication policy](PHASE14_COMMUNICATION_POLICY.md) for the complete authorization, states, restriction, retention and deletion contract; see [executed commands](phase14-evidence/commands.md) for commands, variables, isolation and TLS setup.

## Classification and acceptance matrix

| Capability | Status | Evidence / boundaries |
|---|---|---|
| Booking-linked persisted bidirectional text | IMPLEMENTED / VERIFIED | Real customer/assigned approved technician through BFF/API/PostgreSQL; history survives reload; no unrelated recipient identifier. |
| Authorization and booking isolation | IMPLEMENTED / VERIFIED | Stranger, other booking, nonparticipant admin, inactive/unapproved participants, ownership/assignment changes and returning assignments tested. |
| Assignment revocation / stale drafts | IMPLEMENTED / VERIFIED | Booking epoch changes on relationship changes; mandatory viewed epoch rejects stale send/report; client clears obsolete drafts/keys; old idempotent replay cannot recover former messages. |
| Terminal contact prevention | IMPLEMENTED / VERIFIED | No sends before accepted/active eligibility or after termination. Retained current-epoch history and safety reporting remain available to authorized participants. |
| Persistence/order/pagination/idempotency | IMPLEMENTED / VERIFIED | Bounded pages, monotonic positions, restart/reload persistence, conflict/replay and real PostgreSQL concurrent requests; 320px browser drops a committed response and confirms a single stored retry. |
| Honest message/read/unread status | IMPLEMENTED / VERIFIED | Stored only after commit; explicit intended-recipient acknowledgement; own messages/expired/foreign/old-epoch receipts forbidden. Listing does not fabricate read. Notifications are not delivery receipts. |
| Abuse reporting / operational review | IMPLEMENTED / VERIFIED | Rate-limited booking reports pause contact; admin metadata queue, reason-required audited access to specifically reported evidence only, reasoned restriction/resolution; no general conversation browsing. |
| Sensitive-data protection | IMPLEMENTED / VERIFIED within local tests | No profile phone/address/location fields in thread contracts; legacy technician detail phone redacted; no body in notifications/idempotency/automatic audits. Runtime SQLAlchemy errors hide bound parameters; dedicated test proves private text absent from exception rendering. User-entered text is not promised PII-free. |
| Logical expiry / deletion | IMPLEMENTED / VERIFIED | 30-day message bodies, 90-day report notes/current reason; immediate read-time hiding plus bounded scheduled NULL erasure. PostgreSQL retention/worker/migration tests and worker execution passed. |
| Physical deletion / production operations | UNVERIFIED | MVCC/WAL/backups/replicas, production worker enablement/monitoring and infrastructure at-rest settings not externally verified or deployed. Minimal tombstones/operational audit reasons have separate retention, disclosed in policy. |
| Privacy-preserving genuine calling | BLOCKED | No adapter/provider configuration found; no phone lookup, `tel:` action, simulated call, fabricated connection or masked-number claim. Jurisdiction/provider acceptance not performed. |
| Responsive/accessibility | VERIFIED locally | Strict trusted TLS at 320/390/768/1440; axe and overflow on customer, technician, stranger/error and admin views; actual replies/read acknowledgements, report/review and revocation. Not a claim of exhaustive manual assistive-device certification. |

Messages are not end-to-end encrypted. Production message bodies are not sent to analytics, model prompts, unrelated exports or notification previews. Administrative review reasons are intentionally recorded internal audit data; UI warns against copying message text into them. No claim that arbitrary user-authored text can be perfectly scrubbed is made.

## Final executed results

| Command/suite | Final result | Persisted evidence |
|---|---:|---|
| Full backend, PostgreSQL-enabled | **559 passed**, 1 dependency warning, **124.10s** | `phase14-evidence/backend-complete-final.txt` |
| Focused communication privacy tests | **18 passed**, 1 warning | `privacy-complete.txt` |
| Frontend API tests | **108 passed**, 0 failed/skipped | `frontend-api-complete.txt` |
| Full general Playwright, 1 worker | **293 passed, 87 guarded skips, 0 failures**, 9.5m | `general-definitive.txt`, `browser-summary.json` |
| Legacy Phase4/5 guarded profile | **35 passed** | `browser-legacy45.txt` |
| Legacy Phase2/7 guarded profile | **12 passed** | `browser-legacy27.txt` |
| Phase8/9 matching | **10 passed** | `browser-matching.txt` |
| Phase9 private media acceptance | **4 passed** | `browser-media.txt` |
| Phase10 lifecycle | **4 passed** | `browser-lifecycle.txt` |
| Phase11 notifications | **5 passed** | `browser-notifications.txt` |
| Phase12 technician jobs | **6 passed** | `browser-acceptance.txt` |
| Phase13 location | **5 passed** | `browser-phase13.txt` |
| Provider-unconfigured / real TLS logout replay | **3 passed** | `auth-final.txt` |
| Final Phase14 strict-TLS four widths | **4 passed**, 0 skips/failures, **4.8m** | `phase14-complete.txt` |
| TypeScript, ESLint, production build | PASS | `typecheck-complete.txt`, `lint-complete.txt`, `build-complete.txt` |
| Ruff, compileall, pip dependency check, diff whitespace | PASS | `ruff-final.txt`; final commands executed |
| npm full / production-only audits | **0 vulnerabilities** | `npm-audit.txt`, `npm-audit-production.txt` |
| Trusted local certificate validation | PASS | `certificate-verification.txt`; strict context config |

Browser total: **381 passes across the general and isolated executions**, including four new Phase14 cases (293 + 35 + 12 + 10 + 4 + 4 + 5 + 6 + 5 + 3 + 4). This is an execution count, not a claim that every case is distinct; guarded profiles execute their applicable branches separately. The 87 general skips are explicit profile guards, not unexplained acceptance omissions. General HTTP regression is not counted as TLS/provider acceptance. Live-provider tests remain blocked, not silently promoted to passes.

Final browser production build includes the final epoch/draft, reply/read and legacy-phone changes. A subsequent backend-only `hide_parameters=True` hardening and its new test are covered by the final full 559-test run; browser was not rerun for this non-browser SQL error-rendering option. Some older isolated profiles ran before final narrow communication hardening; their affected communication paths are covered by the final backend and Phase14 strict-TLS suite.

### Failures investigated, not hidden

Earlier general browser attempts had resource-sensitive timeouts (289/4 then 292/1). A clean full one-worker run passed all 293 without weakened timeouts/assertions/security. Early Phase14 selector/loading problems were corrected and all four final widths rerun on a fresh migrated database. A new SQL-error-privacy test initially imported a nonexistent reset helper; it was corrected to the existing cache-reset helper, then focused and full backend reruns passed. The sole remaining backend warning is the existing Starlette TestClient/httpx deprecation, not a failed assertion.

A historical-schema Phase12 fixture was repaired to insert into its reflected migration-era booking table rather than the latest ORM schema; preservation and downgrade assertions remain. Migration 0025 refuses unsafe downgrade when communication data exists.

## Preservation and evidence

**515/515 starting documentation/evidence files are byte-identical** to the initial snapshot, including Phase1–13 reports/evidence. Regression tests wrote 49 historical evidence paths; those outputs were restored from the exact initial snapshot, not recreated from Git or deleted. The initial SHA256 manifest, final comparison and restored-path list are persisted in `phase14-evidence/preserved-documents.json` and `document-preservation.json`. Existing dirty implementation/migrations/tests were preserved; no reset/clean or branch switch was used.

Selected nonsecret logs, browser aggregate statistics, commands and SHA256 inventories live under `docs/phase14-evidence/`. Private keys, bearer tokens, raw traces, dependency directories and database files remain outside Git. Scratch execution artifacts live under `/tmp/fixnear-phase14/` and are not durable deliverables. SHA256 inventories cover selected evidence and relevant implementation files; historical manifests protect the prior reports independently.

## Remaining release/provider gates

1. Configure a genuine legally/technically supported privacy-preserving calling provider in an authorized future environment, then perform real call, failure, abuse, consent and number-privacy acceptance. **BLOCKED here; no calls placed.**
2. Verify production TLS/at-rest infrastructure, deploy/monitor the expiry worker, establish backup/replica retirement and operational access processes. **UNVERIFIED; no deployment performed.**
3. Phase6 real-provider acceptance and existing MapTiler/routing gates remain unchanged. No Phase15 work is included.
