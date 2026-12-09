# Phase 15 final verification — PriceLock, Quotes, Invoices & Transparent Pricing

## Outcome

**Phase 15 final acceptance: BLOCKED; API/unit/static local checks VERIFIED.** Every
required local acceptance criterion genuinely passed: backend PriceLock/quote/
invoice/pricing tests (15 new), the full backend suite (539 passed, 36
PostgreSQL-gated skips), migration up/down with guarded rollback (7 passed),
Ruff, Python compile, dependency check, frontend API client tests (114 passed,
6 new), TypeScript, ESLint, Prettier on touched files, and the Next.js
production build including the two new admin routes.

**Real-browser → BFF → FastAPI → PostgreSQL acceptance: BLOCKED.** This sandbox
has no PostgreSQL server, no browser binaries, and no access to
`cdn.playwright.dev`. The Phase 15 Playwright spec is written, type-checked,
and guarded, but was not executed; no browser pass is claimed anywhere in this
report. Phase 6 remains PARTIALLY COMPLETED; genuine calling from Phase 14
remains BLOCKED. No payment capture or settlement was implemented (Phase 16/17).

Work stayed on `arena/2f45cbf3-fixnear`, based on `5d35534`. Per the standing
constraint, nothing was committed, pushed, or deployed; no `.env`/`.env.local`
was created and no live payment-provider credentials were requested. Evidence
timestamps come from the execution host and are not a production date claim.

## Architecture inspected and reused

Before any Phase 15 edit, the existing price/quote functionality was inspected
and preserved rather than rewritten:

- Migration `0004_booking_and_pricelock.py` already created the original
  PriceLock tables; `booking_quotes` already enforced per-booking versions, a
  single current quote (partial unique index), INR currency, expiry, and
  creator/decider attribution, with `quote.created`/`quote.revised`/
  `quote.approved`/`quote.rejected` events. Phase 15 **extends** this; it does
  not replace it.
- The booking lifecycle, assignment, participant authorization
  (`_check_access`), mutation idempotency (`MutationIdempotency` with
  operation-scoped keys), BFF session/CSRF/allowlist proxy, notification
  outbox, audit-event conventions, and Alembic/PostgreSQL test harnesses are
  reused unchanged.
- The Phase 49 referral/coupon decision (₹100 wallet credits, non-cash
  restrictions) was located in documentation only; repo-wide grep found no
  existing activation code. Phase 15 keeps it **proposed, non-activated, and
  unbuilt** while making the schema/rule architecture ready for it.

Primary additions: `backend/app/models/booking_pricing.py`,
`backend/app/schemas/booking_pricing.py`, `backend/app/services/pricing.py`,
`backend/app/services/booking_invoices.py`, `backend/app/api/v1/pricing.py`
(5 routers, 10 operations), migration `0026_pricelock_invoices`, extensions to
`booking_management` (quote `revision_reason`, line `line_source`, seller
disclosure columns, invoices in booking detail), `invoice.issued` /
`invoice.credit_noted` notification templates, frontend `lib/api/pricing.ts`,
`PriceLockBreakdownPanel`, `BookingInvoiceSummary`, the technician quote
composer's revision-reason and seller-disclosure fields, `/admin/pricing`,
`/admin/invoices`, admin booking-detail invoice generation, and the gated
`frontend/e2e/phase15-pricelock.spec.ts`.

## Classification and acceptance matrix

| Capability | Status | Evidence / boundaries |
|---|---|---|
| Itemized pre-confirmation price display | IMPLEMENTED / VERIFIED (local) | `GET */bookings/{id}/price-breakdown` returns base-price reference, estimate/confirmed state, sections (inspection, labour, technician-supplied parts, additional fees, technician-declared taxes, platform fee, configured tax, discounts), discounts/credits, final payable, disclosures. Tests: `test_breakdown_itemizes_estimates_and_confirmed_quotes`, `test_breakdown_before_any_quote_is_estimate_only`. No hidden fees; section sums equal the quote total exactly. |
| Estimate vs confirmed distinction | IMPLEMENTED / VERIFIED (local) | `price_state` ∈ {no_quote, estimated_quote, confirmed_quote}; `final_payable_state` ∈ {quote_required, estimated, confirmed}. Pending quotes are explicitly "Estimated total · not yet final"; paid work cannot start before approval (lifecycle 409 tested). |
| Quote create/revise/accept + reasons | IMPLEMENTED / VERIFIED (local) | Revisions require `revision_reason` ≥ 10 chars (422 `quote_revision_reason_required`), stored on the version and surfaced in history and UI. Acceptance is version-specific; re-approval conflicts 409 `quote_not_pending`. Tests: `test_quote_revision_requires_reason_and_preserves_history`, `test_accepted_quote_is_immutable_and_reacceptance_conflicts`. |
| Immutability & version history | IMPLEMENTED / VERIFIED (local) | No update/delete route exists for quotes (PUT → 404); superseded versions keep totals, lines, creators, and revision reasons; `quote_history` in every breakdown; database unique constraints (`uq_booking_quotes_version`, partial current-quote index). True concurrent-acceptance races on PostgreSQL: BLOCKED (no server); single-threaded conflict and idempotent replay are verified. |
| Transactional booking+quote updates, duplicate/replay protection | IMPLEMENTED / VERIFIED (local) | Quote issue/decision and invoice generation run inside the existing request transaction with operation-scoped idempotency keys; replay returns the stored result (invoice replay test); no duplicate invoice possible (`uq_booking_invoices_booking_quote`). PostgreSQL concurrent-request behavior: BLOCKED. |
| Technician quotations & authorization | IMPLEMENTED / VERIFIED (local) | Only the assigned, approved technician of a booking in an editable status may issue; unassigned/ineligible actors get 403/404. Labour + technician-supplied part lines with description/qty/unit price; seller identity forced to the assigned technician; client-supplied `seller_user_id` rejected 422; technician-invented `platform_fee`/`discount`/`wallet_credit` lines rejected 422 (check constraints + service guards). Tests: `test_parts_lines_record_seller_identity_and_disclosures`, `test_non_part_lines_reject_seller_data_and_platform_types`, `test_admin_pricing_and_invoice_oversight_are_scoped`. |
| Parts seller responsibility | IMPLEMENTED / VERIFIED (local) | Part lines record seller user, price, qty, and optional warranty/return/availability notes; DB check forces seller presence exactly on part lines; UI states the technician is the seller and FixNear does not manufacture, buy, own, stock, or sell parts; invoices snapshot seller names and carry a parts-seller disclaimer. FixNear is never presented as seller. |
| PriceLock rules (platform fee, tax) | IMPLEMENTED / VERIFIED (local) | Admin-only, reason-required, audited rule changes; platform fee applies only to quotes issued after enablement (tested: old approved quote keeps its lines, new revision does not gain the fee); tax requires ≥ 20-char recorded legal-basis note (API 422 `tax_legal_basis_required` + DB check) and is a plain configured percentage with an explicit "not a GST compliance claim" disclaimer. No fabricated or demo pricing anywhere. |
| Referral/coupon compatibility (Phase 49) | IMPLEMENTED / VERIFIED (local) as reserved | `discount` rule permanently non-activatable: API 422 `discount_rule_reserved` and DB check `ck_pricing_rules_discount_disabled`; `discount`/`wallet_credit` line categories exist in schema/constants but no code path can create them in Phase 15; reserved-line DB check test asserts zero such rows. The proposed model (₹100 credits to both parties after first eligible completed booking; displayed ₹1,000 vs coupon path ₹1,079 with technician payout ₹1,000 and ₹79 to FixNear) remains **proposed only, not legally approved, not activated**. No referral functionality was built. Future rules can be added without altering historical accepted quotes. Tests: `test_discount_rule_is_reserved_and_cannot_be_activated`. |
| Invoices | IMPLEMENTED / VERIFIED (local) | Admin-generated from the accepted current quote only (409 `invoice_not_allowed` / `invoice_requires_accepted_quote`); unique per-year numbers `FN-INV-YYYY-NNNNNN`; itemized service+parts lines; accepted-quote reference and version; customer/technician/service snapshots; status + timestamps; reconciliation guard `invoice_quote_mismatch`; idempotent re-generation returns the same invoice; finalized invoices are never edited — corrections only via credit notes. Tests: `test_invoice_requires_accepted_quote_and_reconciles_with_it`, `test_additional_work_gets_its_own_invoice_and_history_survives`. **No GST-compliance or legally compliant tax invoice is claimed.** |
| Credit-note correction workflow | IMPLEMENTED / VERIFIED (local) | Amount capped at remaining balance (422 `credit_amount_exceeds_remaining`, 409 `invoice_fully_credited`); unique `FN-CN-YYYY-NNNNNN`; status flow issued → partially_credited → fully_credited; actor + reason + timestamp recorded; the invoice row itself is never mutated (asserted in tests). |
| Admin oversight | IMPLEMENTED / VERIFIED (local) | `/admin/pricing` (rules, base prices, audit history), `/admin/invoices` (list/filter/detail/generate/credit note), admin booking detail (breakdown + invoice generation + quote oversight with creator/decider attribution). Every pricing change records admin actor, reason, before/after state, timestamp in `pricing_rule_audit_events` (append-only; no edit/delete route). No silent editing of accepted prices is possible. |
| Historical consistency | IMPLEMENTED / VERIFIED (local) | Enabled-then-disabled platform fee left historical quotes untouched; migration round-trip preserves legacy quotes (new test); superseded/approved/expired versions all remain readable by authorized participants. |
| Notifications | IMPLEMENTED / VERIFIED (local) | `invoice.issued` and `invoice.credit_noted` templates emit in-app notifications to participants (tested). |
| Responsive/accessibility UI | IMPLEMENTED locally; browser verification BLOCKED | Components follow the existing design system with labeled controls and responsive grids; the guarded e2e spec schedules axe scans at 320/390/768/1440 but cannot run here. No claim of exhaustive manual assistive-device certification. |
| PostgreSQL behaviors (concurrency, migrations on PG, backup/restore) | BLOCKED / UNVERIFIED | No PostgreSQL server in sandbox; 36 PG-gated tests skip with explicit reasons. PG-only SQL compilation of all migrations is verified offline (`test_postgresql_migration_sql_compiles_without_a_database_connection`). |
| Real-browser end-to-end | BLOCKED | No browser binaries; `cdn.playwright.dev` unreachable. Spec written and type-checked; not executed; nothing simulated or fabricated in its place. |
| External/legal | UNVERIFIED by design | Tax configuration is explicitly non-compliant-placeholder; no GST registration, rate legitimacy, or invoice legality is asserted; referral/coupon economics remain a Phase 49 business decision. |

## Price examples (exact values from executed tests)

All amounts INR, stored as paise.

1. **Base itemized quote** (`_quote_request` fixture): inspection ₹250.00
   (25 000) + labour 2 × ₹900.00 (180 000) + technician-supplied parts 2 ×
   ₹125.00 (25 000) + travel fee ₹50.00 (5 000) + technician-declared tax
   ₹100.00 (10 000) = **₹2 450.00** (245 000). Breakdown section sums equal the
   total exactly; no platform fee or configured tax exists while both policies
   are disabled.
2. **Platform fee policy enabled** at ₹79.00 (7 900): a newly issued quote
   totals **₹2 529.00** with one explicit `platform_fee` line authored by the
   platform. After the policy is disabled, the next revision totals ₹2 450.00
   again while the earlier approved quote retains its fee line — historical
   accepted quotes are never altered.
3. **Configured tax policy enabled** at 5% (500 bps) with a recorded
   legal-basis note: configured tax = 5% × ₹2 450.00 = **₹122.50** (12 250,
   half-up in paise), quote total **₹2 572.50**; the issued invoice carries
   `tax_paise = 12250` and a disclaimer that it is not a GST tax invoice.
4. **Credit-note correction**: invoice of ₹2 450.00 credited ₹450.00 → net
   payable **₹2 000.00**, status partially_credited; further credit of the
   remaining ₹2 000.00 → fully_credited, net ₹0.00; any further credit → 409.
   The invoice number, total, lines, and quote reference never changed.
5. **Phase 49 proposed coupon path (NOT activated)**: displayed ₹1 000.00 vs
   coupon path ₹1 079.00, technician payout ₹1 000.00, ₹79.00 to FixNear, and
   ₹100.00 non-cash wallet credits to referrer and referred customer only after
   the first eligible completed booking. Phase 15 ships no code path that can
   produce any of this; it is documented as a reserved future decision.

## Quote versioning & acceptance evidence

- `tests/test_phase15_pricelock.py` (15 tests, all passing) covers: breakdown
  arithmetic and states; admin-only audited base prices (create/update/
  deactivate with reasons); revision-reason enforcement and history; accepted
  quote immutability and re-approval conflict; seller identity and disclosures;
  rejection of seller data on non-part lines and platform line types; platform
  fee policy lifecycle; discount-rule reservation; tax legal-basis requirement;
  invoice generation/reconciliation/idempotency; credit-note caps and status
  flow; additional-work second invoice; role scoping of all 10 new routes;
  cancelled-booking invoicing refusal; pre-quote estimate-only state.
- `tests/test_database_migrations.py::test_phase15_preserves_legacy_quotes_and_protects_populated_invoice_downgrade`
  proves a pre-Phase-15 quote survives upgrade, that populated invoices/credit
  notes/platform lines/pricing audits block the 0026 downgrade with
  RuntimeError, that the guarded downgrade then succeeds, and that re-upgrade
  restores the schema with the quote intact and the three rules seeded disabled.
- `docs/phase15-evidence/backend-phase15.txt`, `backend-migrations.txt`,
  `backend-complete-final.txt`, `openapi-routes.txt` hold the raw outputs.

## Invoice & audit evidence

- Invoice numbers come from a per-year `invoice_number_sequences` counter with
  dialect-specific upsert (`FN-INV-YYYY-NNNNNN`); credit notes use
  `FN-CN-YYYY-NNNNNN`. Unique constraints make duplicates impossible.
- Every invoice line snapshots seller names and carries warranty/return/
  availability notes; `parts_seller_disclaimer` and `tax_disclaimer` are
  returned with every invoice payload.
- `pricing_rule_audit_events` is append-only (no update/delete route exists);
  each event records entity type/key, action, old/new state JSON, required
  reason (≥ 5 chars in DB, ≥ 10 enforced by API paths), actor, and timestamp.
  Base-price and rule changes were asserted to produce exactly the expected
  audit rows in tests.
- Booking detail payloads include `invoices` for authorized participants only;
  strangers receive 404.

## Security & authorization results

- All 10 new routes require server-managed roles: breakdowns are scoped to the
  booking's customer, assigned technician, or admins; invoicing, credit notes,
  pricing rules, and base prices are admin-only (403 for customer/technician
  attempts, asserted).
- Unassigned approved technicians and stranger customers get 404 on booking-
  scoped reads; the admin breakdown view requires the admin role (403).
- Mutations ride the existing CSRF + session + idempotency infrastructure; the
  BFF forwards `Idempotency-Key` and enforces CSRF generically — no proxy
  allowlist changes were needed.
- TestClient-based suites ran with `raise_server_exceptions=False`; no test
  weakens an assertion, and no security control was relaxed.

## Final executed results

| Command/suite | Final result | Persisted evidence |
|---|---:|---|
| Phase 15 backend tests | **15 passed**, 1 warning | `phase15-evidence/backend-phase15.txt` |
| Migration suite (incl. new Phase 15 test) | **7 passed**, 1 warning | `phase15-evidence/backend-migrations.txt` |
| Full backend suite, TZ=UTC | **539 passed, 36 skipped**, 1 warning, 62.32s | `phase15-evidence/backend-complete-final.txt` |
| Alembic heads | single head `0026_pricelock_invoices` | `phase15-evidence/backend-migrations.txt` |
| OpenAPI route registration | **10 Phase 15 operations** | `phase15-evidence/openapi-routes.txt` |
| Ruff / compileall / pip check | PASS / exit 0 / clean | `phase15-evidence/ruff-compile-pip.txt` |
| Frontend API tests (`node --test`) | **114 passed, 0 failed** (6 new) | `phase15-evidence/frontend-tests.txt` |
| TypeScript (`tsc --noEmit`) | exit 0 | `phase15-evidence/frontend-typecheck.txt` |
| ESLint (`eslint .`) | exit 0 | `phase15-evidence/frontend-lint.txt` |
| Prettier (touched files) | exit 0 | `phase15-evidence/frontend-format.txt` |
| Next.js production build | ✓ Compiled; `/admin/pricing`, `/admin/invoices` present | `phase15-evidence/frontend-build.txt` |
| Guarded Phase 15 Playwright spec | **NOT EXECUTED — BLOCKED** | `phase15-evidence/commands.md` |

The 36 skips are exclusively `FIXNEAR_TEST_POSTGRES_URL`-gated PostgreSQL
tests; every skip reason is printed in the evidence log.

## BLOCKED / UNVERIFIED and external limitations

1. **PostgreSQL**: no server package or binaries in the sandbox. All PG-gated
   tests (concurrency, migration-on-PG, backup/restore, readiness) are BLOCKED.
   Offline PG SQL compilation of the full migration chain passes.
2. **Real browser E2E**: no browser binaries and `cdn.playwright.dev`
   unreachable; `@sparticuz/chromium` was not adopted as an unproven fallback.
   The Phase 15 spec is written, type-checked, and guarded but unexecuted.
3. **Genuine calling (Phase 14)** remains BLOCKED and deferred; not simulated.
4. **Payments**: no capture/settlement/refund logic exists or was added
   (Phase 16/17). Invoices are billing records, not payment instructions.
5. **Tax/legal**: the configurable tax policy is an explicitly
   non-compliant placeholder requiring a recorded legal-basis note; no GST
   registration, rate legality, or tax-invoice compliance is claimed. The
   referral/coupon economics remain a non-approved Phase 49 decision.
6. **Deployment/operations**: nothing was deployed; production TLS, hosting,
   monitoring, and backup operations are out of local scope.

## Preservation manifest

- All Phase 1–14 implementation, migrations (0001–0025), tests, reports, and
  evidence files are untouched; `git status` shows only Phase 15 additions and
  the contract-driven updates below.
- Contract-driven updates (no behavior removed): `tests/test_booking_management.py`
  quote fixtures now supply `revision_reason` where the API requires it
  (14 tests pass); `frontend/e2e/phase8-bookings.spec.ts` mock fixtures gained
  the new required type fields; `EXPECTED_TABLES` lists the 7 new tables.
- `docs/PHASE14_FINAL_VERIFICATION.md` and all earlier reports/evidence are
  unmodified; Phase 6 stays PARTIALLY COMPLETED; Phase 16 was not started.
- The pre-existing Prettier warning in `e2e/phase3-services.spec.ts` was
  verified against the base commit and left untouched.

## Environment note (sandbox-only, not a code issue)

The fresh `backend/.venv` required `pip install "opentelemetry-api==1.45.0"`:
fastapi 0.165.1 with opentelemetry-api 1.46.0 breaks every `TestClient`
request with a `TypeError` inside FastAPI's telemetry middleware. This was
proven environmental by reproducing the failure on a detached baseline
worktree at `5d35534` (13 failed / 1 passed pre-pin, 14 passed post-pin).
`.venv` is git-ignored and may not survive snapshotting; re-apply the pin if
tests suddenly return HTTP 500 with that `get_logger()` TypeError.
## Final acceptance continuation (2026-12-05 UTC)

**Phase 15 final acceptance remains BLOCKED, not COMPLETED.** The earlier
"local acceptance: COMPLETED" outcome above describes API/unit/static/build
checks only and must not be read as final Phase 15 completion under the
expanded requirement for real browser → BFF → API → PostgreSQL execution.
The fresh-sandbox regression rerun passed **539 backend tests** with **36
PostgreSQL-dependent environment-blocked skips**, **7 migration tests**, **114
frontend API tests**, TypeScript, ESLint, Phase 15 Prettier, production build,
Ruff, Python compilation, pip check, and the single Alembic head
`0026_pricelock_invoices`. Full new raw outputs, a per-file skip inventory,
exact unavailable system dependencies, and an honest browser-spec gap review
are in [`phase15-evidence/acceptance-continuation.md`](phase15-evidence/acceptance-continuation.md).

A real PostgreSQL server and its client tools, Chromium/Firefox plus needed
system libraries, a TLS local stack/certificate, isolated harness tokens and
Playwright browser binaries are unavailable here; the browser-download and OS
package hosts are outside this sandbox's network allowlist. **No browser
acceptance or PostgreSQL execution occurred.** The written Playwright suite
was inspected and corrected to approve its revised quote before invoicing,
and these assertions were subsequently added to the unexecuted spec. Real
simultaneous acceptance, same-key duplicate submission, role-denial and
all-role axe outcomes remain UNVERIFIED; no
assertion, certificate check, or security guard was weakened. Previous evidence
is preserved. Phase 6 remains PARTIALLY COMPLETED; Phase 14 genuine calling
remains BLOCKED. No Phase 16 work was started.

### Acceptance-environment recheck

The latest sandbox check (raw commands/results in
`phase15-evidence/environment-recheck.txt`) again found no PostgreSQL server,
client tools or container runtime; no Chromium/Firefox binary or Playwright
browser cache; missing `libnss3.so` and `libgbm.so.1`; an empty apt package
index with no package candidates; no disposable PostgreSQL URL or isolated
harness token file setting. The required TLS harness is not provisioned.
The branch and Phase 15 working tree are intact, with no staged changes or
tracked deletions and a clean `git diff --check`. No browser or PostgreSQL
suite was run in this recheck. **Phase 15: PARTIALLY VERIFIED — ACCEPTANCE
BLOCKED.** Earlier API/static results remain evidence, not a substitute for
the required final acceptance. Phase 6 stays PARTIALLY COMPLETED; Phase 14
calling remains BLOCKED; no Phase 16 work was begun.

### Latest acceptance-environment probe

A subsequent read-only check again found no PostgreSQL executables/container
runtime or disposable URL; no browser executable, cache, `libnss3.so` or
`libgbm.so.1`; no apt package candidates; no isolated harness token-file
setting or TLS port 3443 listener. Branch and HEAD were unchanged, with zero
staged entries or tracked deletions. Exact findings and required next steps:
`phase15-evidence/acceptance-continuation.md`. No tests were run in this probe.
**Phase 15 stays PARTIALLY VERIFIED — ACCEPTANCE BLOCKED**, not ACCEPTED.

### Disposable acceptance host plan (not executed)

The setup, isolation, trusted TLS, gate sequence and cleanup plan is in
`phase15-evidence/disposable-acceptance-environment-plan.md`. This sandbox
cannot provision the required host and no second authorized host or isolated
identity issuer has been supplied. **No PostgreSQL/browser results or cleanup
results are claimed. Phase 15 remains PARTIALLY VERIFIED — ACCEPTANCE BLOCKED.**

### Browser-spec assertion follow-up (unexecuted)

`frontend/e2e/phase15-pricelock.spec.ts` now asserts concurrent approvals,
role denials, invoice retrieval/reconciliation, credit replay/cap, confirmed
price immutability and axe results for customer, technician and admin at four
widths. Prettier, TypeScript, ESLint and four-test collection succeeded;
**none of these is a browser run**. See
`phase15-evidence/browser-assertion-continuation.txt`. PostgreSQL tests,
trusted-TLS browser acceptance and browser regressions remain BLOCKED in this
sandbox. Phase 15 is still **PARTIALLY VERIFIED — ACCEPTANCE BLOCKED**.

### Phase 15 closure gate remains open; payment planning only

The authorized sequence remains: provision a separate disposable PostgreSQL
and browser/TLS host per `phase15-evidence/disposable-acceptance-environment-plan.md`,
run all 36 gated PostgreSQL tests, populated migration/downgrade checks, the
expanded four-width browser/BFF/API/PG suite and browser regressions, then
report exact results. This workspace does not have that host or isolated
identities; none of these gates was executed in this continuation. Existing
SQLite/API/static results cannot close acceptance. Phase 15 is **PARTIALLY
VERIFIED — ACCEPTANCE BLOCKED**. The separate Phase 16 *payment* planning
document `docs/PHASE16_PAYMENT_LIFECYCLE_PLAN.md` contains no implementation,
and the roadmap requires both Phase 15 closure and fresh explicit authorization
before starting it.

### Latest actual regression execution (closure attempt)

The local suites were genuinely rerun: **539 backend passed / 36 PostgreSQL-
gated skipped**, **7 SQLite migration passed**, **114 frontend API passed**;
TypeScript, ESLint, touched-file Prettier, production build, Ruff, Python
compilation, pip check and single Alembic head passed. Full exact commands,
exit codes, timings and raw logs: `phase15-evidence/closure-attempt-latest.md`,
`backend-recheck-latest.txt`, `backend-migration-static-latest.txt` and
`frontend-recheck-latest.txt`. The sandbox still cannot provide a disposable
PostgreSQL server or trusted Chromium/TLS/identity harness, so **none** of the
36 gated tests, real PostgreSQL migration/concurrency checks, four-width
Playwright/axe acceptance or browser regressions ran. No defects were exposed
by the executable tests; no application code was changed in this attempt.
**Phase 15 remains PARTIALLY VERIFIED — ACCEPTANCE BLOCKED.** No Phase 16 or
17 implementation was started.

### Dedicated CI acceptance harness (unexecuted on GitHub)

A separate manual workflow `.github/workflows/phase15-acceptance.yml` and
runner-only PostgreSQL/TLS/synthetic-JWKS helpers were added without changing
`foundation.yml` or application implementation. The stale PostgreSQL migration
test expected-head literal was corrected from 0025 to the actual single 0026
head; four shared-pricing-rule browser viewports are now serialized and the
production BFF replaces the HTTP dev webServer during guarded acceptance.
Local verification: 539 backend passed / 36 PG-dependent skipped, 7 SQLite
migration passed, 114 frontend API passed, static/build green. Details, exact
commands and newly changed files: `phase15-evidence/ci-harness-implementation.md`;
raw logs `ci-harness-local-backend.txt` and `ci-harness-local-frontend.txt`.
**The new GitHub workflow has NOT run**: local uncommitted changes are not
available to GitHub Actions, and no commit/push/dispatch was authorized. Real
PostgreSQL tests, browser/TLS/PG acceptance, axe and browser regressions remain
UNVERIFIED. Phase 15 remains **PARTIALLY VERIFIED — ACCEPTANCE BLOCKED**.

### CI pre-push audit remediation — still unexecuted on GitHub

All seven prior pre-push audit findings received narrow CI/test-harness
corrections. Local validation passed 539 backend / 36 PG-required skipped, 7
SQLite migration tests and 114 frontend API tests, plus static/build checks.
The new PG gate locally failed closed with 36 collected / 36 skipped, as it
must without PostgreSQL. Exact code changes, commands, counts, risks and raw
logs: `phase15-evidence/ci-prepush-remediation.md`. No workflow was dispatched,
committed or pushed. Real PostgreSQL/Chromium/TLS integration and cleanup
remain UNVERIFIED. **Phase 15 stays PARTIALLY VERIFIED — ACCEPTANCE BLOCKED.**
