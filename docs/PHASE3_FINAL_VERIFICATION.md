# FixNear Phase 3 — Services, Categories & Service Guides

**Final status: COMPLETED AND VERIFIED (locally)**

Date: 2026-11-30. Scope is service discovery, six service guides and their handoff into the existing booking/authentication flow. This is not a production deployment, provider certification or completion of downstream roadmap phases.

## A. Initial repository and Git state

- Branch: `arena/7d337823-fixnear`.
- HEAD/base: `691538b43f42a326912d4fde683275ba655e0269`.
- Working tree was already dirty with Phase 1 foundation changes and Phase 2 homepage implementation, tests, reports and screenshots. These were preserved, not reset or stashed.
- Before Phase 3 edits, captured a SHA256 baseline of **472 existing tracked/untracked nonignored files** at `/tmp/fixnear-phase3-baseline.json`.
- Inspected App Router service pages, shared home tokens/navigation/footer, service presentation components, catalog client/BFF, backend public catalog API/service queries, SQLAlchemy category/service models, existing migration seed, booking creation, login redirect, backend booking assignment lifecycle and Playwright tests.

## B. Existing Phase 3 functionality discovered

| Feature | Initial classification | Audit result / action |
|---|---|---|
| Six established service routes | COMPLETE | Preserved slugs and routes; no duplicate pages |
| Public catalog list/detail API | COMPLETE | Existing q/category filtering, active-only visibility and identifiers reused |
| Database model and seed | COMPLETE | Six services grouped under two managed categories; no new tables, migrations or seed edits |
| Category-specific problems, scope, FAQs | COMPLETE | Existing database content retained as the customer-facing source |
| Shared navigation/footer | COMPLETE | Reused Phase 2 components |
| Real area-based professional discovery | COMPLETE for existing contract | Existing separate location-discovery component retained; ordinary text search does not filter geography |
| Directory search | PARTIALLY IMPLEMENTED | Previously fetched catalog then searched locally; now requests backend q and restores URL state |
| Directory API failure | BROKEN | Previously substituted local illustrative guides; now explicit error/retry, no production fallback |
| Guide API failure | BROKEN | Previously rendered a local guide before/after failed API checks; now loading/error/retry or unpublished state |
| Guide styling and metadata | PARTIALLY IMPLEMENTED | Scoped public identity and guide Open Graph added, established unique metadata retained |
| Professional safety guidance | MISSING as explicit section | Added six distinct editorial safety/inspection sections |
| Booking service selection | PARTIALLY IMPLEMENTED | Existing slug handoff retained; unavailable selection no longer silently becomes first service |
| Login return to selected service | MISSING | Added narrow same-origin booking return policy while preserving technician/admin destinations |
| Physical Android / external identity-provider verification | BLOCKED as verification evidence | Not represented as tested or completed |

## C. Completed service pages and identifiers

The API is authoritative for active services and names. “Six categories” in customer language are **six Service records**, not six new database ServiceCategory records. Existing category groups remain `appliance-repair` and `home-systems`. Active publication remains controlled by existing privileged catalog management; no extra services were added or enabled.

| Customer guide | Existing slug | Service UUID in real disposable catalog | Group slug |
|---|---|---|---|
| AC Repair | `ac-repair` | `5a12f0f2-d609-5295-83d3-cdeab612be13` | `appliance-repair` |
| Refrigerator Repair | `refrigerator-repair` | `a468cb15-8cb9-5ac7-bff8-ba2fbf8f0b16` | `appliance-repair` |
| Washing Machine Repair | `washing-machine-repair` | `5fbbe12e-0000-572e-9bdd-af0d1d89b231` | `appliance-repair` |
| RO Water Purifier Repair | `ro-repair` | `db2e9a54-5666-5715-a55f-bb5a6301a76f` | `appliance-repair` |
| Electrical Services | `electrical` | `0fdbc02d-ae76-5e11-83b7-a4a84c693eec` | `home-systems` |
| Plumbing Services | `plumbing` | `21a441e9-a0bf-5c03-86d4-5df7fe13db06` | `home-systems` |

These UUIDs are verification observations, not hardcoded production selection values. Frontend navigation passes the existing service slug; the booking backend resolves and validates it against active catalog data.

The directory now uses the requested headline and supporting text, existing responsive cards/icons, real catalog states, group filters and backend q search. Added the existing truthful how-booking-works section beneath selection guidance. No diagnoses, prices, availability promises or additional active services invented.

## D. Six detailed guide implementations

Every guide retains its database-provided name/description, common problems, possible inspection scope, FAQs and related guide slugs. Shared structure includes service-specific icon and topics illustration, common concerns, possible scope, professional guidance, actual workflow, PriceLock explanation, FAQ, related guides and booking CTAs at hero and page end.

Distinct added guidance:
- **AC:** persistent cooling/airflow changes, indoor water leakage and unusual noise; no refrigerant handling or electrical dismantling; installation/maintenance scope must be confirmed rather than assumed available.
- **Refrigerator:** temperature inconsistency, sealing, sounds and leakage; no dismantling electrical/refrigerant systems; manufacturer guidance for food storage.
- **Washing machine:** drainage/inlet/spin/door problems, severe vibration and leaks; no forcing locked doors or reaching moving parts.
- **RO:** flow, leaks, unusual operation, inspection and filter requests; explicitly cannot establish drinking-water safety/quality.
- **Electrical:** switches/sockets/lights/wiring/breakers; avoid damaged/exposed components; no live wiring or opening panels; qualified assistance and emergency escalation where appropriate.
- **Plumbing:** taps/pipes/drainage/flush/fittings/flow; avoid contaminated water; no gas-line or hazardous repair instructions.

Editorial safety content is not a second service catalog. Database content remains authoritative for publication and offerings. Category-specific accent treatments, iconography and actual issue topics distinguish the six illustrations within the shared layout. No unrelated stock imagery or fictional service records.

## E. Backend and API integration

- Existing `listPublicServices({ q }, { signal })` and `getPublicService(slug)` clients reused; no duplicate API client.
- Browser uses existing `/api/backend/v1/services` BFF to real FastAPI `/api/v1/services` list/detail endpoints.
- Backend already hides inactive services and services under inactive categories; no backend source changes required.
- Search requests are debounced 250ms and abort stale requests. A separate unfiltered catalog request supplies group choices/total without using a local authoritative array. Errors from the result request are visible and retryable.
- Guide loader never substitutes a local production guide. 404 means unpublished/not found; transport/server failures show retry. A successful guide remains usable if only optional related-catalog loading fails.
- Navigation/footer remain mounted while guide data loads, fixing a real mobile-menu race discovered during verification.
- Existing privileged admin publication remains the approval mechanism. Exactly six active services were present in the inspected local catalog; no additional service was created or silently enabled.
- No new dependencies, backend edits, migration edits, schema changes, credentials or production database access.

## F. Search and booking integration results

- Backend q receives the actual customer search text; service groups are derived from API data and used as directory filters.
- URL q/group restoration and popstate handling implemented. Existing unrelated parameters (tested `ref=guide`) remain intact when search changes. Input follows backend q limit of 100 characters.
- All six guide CTAs navigate to `/bookings/new?service=<existing-slug>`. Opening a guide creates no booking.
- Existing booking form/authorization/idempotent submission logic reused; no fake booking form or automatic submission.
- Anonymous unauthorized booking access navigates to `/login?next=<encoded-booking-route>` retaining the selected slug.
- After a successful existing login/profile lookup, only a narrowly allowlisted `/bookings/new` destination with optional safe service slug can override the customer default. Protocol-relative/external destinations are rejected; admin/technician role destinations remain unchanged.
- An unavailable initial service produces a visible error and explicit empty required option, rather than silently choosing the first active service.
- Actual operations-controlled eligible assignment/technician acceptance and quote lifecycle descriptions retained. No instant appointment or guaranteed assignment claims.

Real local BFF/PostgreSQL checks: **14 assertions passed** across list, six detail identifiers, refrigerator search, inactive service list/detail, inactive category list/two details and final restored catalog. Only the disposable `fixnear_test_phase2` database (created during Phase 2) was used. Temporary activity-flag changes were committed only inside this isolated test database for cross-process visibility and restored in `finally` blocks; final catalog has six active guides. No real customer or booking data was changed.

## G. UI and responsive improvements

Public palette inherited from Phase 2 `.public-home`; additional `.public-services` styles replace legacy green public surfaces with navy/indigo/lavender/neutral backgrounds. Amber accents, appropriate muted text, responsive cards, consistent Lucide sizing and existing buttons retained. Added service-specific accent borders and safety cards. Workflow now uses a balanced three-column desktop grid for six steps.

Verified directory **and every guide** at 320, 360, 390, 430, 768, 1024 and 1440px. Tests assert no document horizontal overflow, visible guide content, working booking destinations and no page runtime errors. Existing keyboard mobile navigation, reduced-motion, search/filter and homepage regression tests retained. Physical Android hardware was not available; tests use Chromium mobile-sized viewports, not a claim of device certification.

## H. Accessibility and SEO

- Existing semantic headings, labels, focus styles, FAQ controls, breadcrumbs and reduced-motion behavior preserved.
- Corrected inherited invalid workflow list markup: ordered-list children are now actual list items, with reveal animation inside each item.
- Axe WCAG A/AA scans pass on the directory and an electrical guide; other existing automated scans also pass in full suite. No axe exclusions added.
- Unique existing six guide titles/descriptions retained; guide-specific Open Graph title/description added and directory Open Graph added.
- Slug route syntax/length is validated before rendering; inactive/unpublished content offers no booking CTA.
- No invented canonical domain, ratings, review counts, structured business addresses or guarantees. No canonical emitted without a configured real-domain architecture.
- Descriptive illustration accessible names identify guide topics, not live job/estimate records.

## I. Files created, modified, deleted

**Modified (10 existing files, relative to Phase 3 baseline):**
1. `frontend/app/globals.css` — scoped public-service surfaces and text treatment.
2. `frontend/app/services/page.tsx` — shared public palette wrapper and directory Open Graph.
3. `frontend/app/services/[slug]/page.tsx` — syntax validation and guide-specific Open Graph.
4. `frontend/features/services/components/ServiceCatalog.tsx` — backend search, API states/retry, URL handling, requested hero and workflow.
5. `frontend/features/services/components/ServiceDetailLoader.tsx` — remove preview fallback; retry/unpublished states; stable shared navigation shell.
6. `frontend/features/services/components/ServiceDetailPage.tsx` — safety sections, valid workflow list, final booking CTA, shared-shell reuse.
7. `frontend/features/services/components/ServiceIllustration.tsx` — service-specific accent and honest guide-topic labeling.
8. `frontend/features/bookings/components/CustomerBookingCreatePage.tsx` — retain selection across login, unavailable selection error/required placeholder.
9. `frontend/app/login/page.tsx` — restricted customer booking return, preserving privileged role destinations.
10. `frontend/e2e/services.spec.ts` — requested headline expectations updated; all original coverage/assertions retained.

**Created:** `frontend/features/services/data/professional-guidance.ts`, `frontend/e2e/phase3-services.spec.ts`, this report and 14 screenshots under `docs/phase3-evidence/`.

**Deleted:** none. No unrelated dashboard/demo functionality removed or expanded.

## J. Tests executed and exact counts

Final-source verification:

| Check | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Frontend API (`npm run test:api`) | **84** | **0** | **0** |
| Full Playwright Chromium suite | **274** | **0** | **0** |
| Real disposable PostgreSQL/BFF manual assertions | **14** | **0** | **0** |

Additional command checks: **ESLint passed; strict TypeScript passed; production Next build passed; `git diff --check` passed.** Final full browser suite completed in **4.4 minutes** using Chromium 158.0.8127.0 against the production Next server and real isolated TLS FastAPI upstream. `FIXNEAR_E2E_REAL_CATALOG=1` enabled the existing unintercepted catalog integration.

17 Phase 3 tests cover seven widths × seven routes, backend query and URL restoration, directory loading/error/retry/empty, unpublished/failing guides, anonymous booking handoff, axe, isolated successful customer login return, rejected external return, preserved technician redirect and unavailable selection. Isolated login responses are test fixtures, not evidence of a live external identity-provider session. The ordinary catalog/guide/anonymous-authorization tests reach the actual local BFF/FastAPI database.

Existing Phase 2 homepage tests remain in the passing full suite. Existing legacy dashboard/demo tests remain regression coverage only, not completion evidence for those roadmap products.

Failures were resolved rather than suppressed: first requested-headline expectations and total timing; then invalid workflow list semantics and navigation remount race; then the native select's missing empty option found by the additional unavailable-selection test. Final result is a **complete full-suite run**, not just failed-test reruns. One build invocation initially failed correctly because the mandatory production allowed-host env was omitted; rerun used explicit local allowlisted hosts, without weakening host policy.

Backend source was not modified, so no new pytest/Ruff/compilation/migration result is claimed. Existing migrations/schema and Phase 1 verification remain unchanged.

## K. Browser screenshots

Fourteen full-page screenshots of **actual local API-backed catalog content**, reduced motion enabled for deterministic captures:
- `docs/phase3-evidence/services-390.png`, `services-1440.png`.
- `{ac-repair,refrigerator-repair,washing-machine-repair,ro-repair,electrical,plumbing}-{390,1440}.png` in the same directory.

Mobile directory and desktop electrical screenshots visually inspected. All guide/directory widths also have automated overflow/runtime/CTA checks; this is not a claim that every screenshot received exhaustive manual design review.

## L. Known limitations / blocked functionality

- No live external email/identity-provider authentication, production service coverage, paid provider operations, actual technician acceptance or production booking lifecycle was exercised. This phase verifies discovery and handoff, not downstream product phases.
- Physical Android, Safari, Firefox, screen-reader hardware and field performance measurements not verified.
- Metadata for the six established guides remains build-time editorial metadata, while visible content is current API content; later admin content changes require a rebuild to refresh those metadata descriptions. Unknown newly published slugs keep the existing generic metadata; no additional service was published here.
- Public inactive/missing guides render a clear client-side unpublished state after the API returns 404; the established prerendered route may still have an HTTP 200 document shell. Malformed slug syntax uses Next notFound. No claim of server-side dynamic inactive-route status propagation.
- Existing legacy simulated/demo workspaces and inherited SQLite migration seed compatibility limitation remain unchanged and are not completed roadmap capabilities.
- Optional related-catalog failure does not block an already successful guide response; no local fallback related cards are introduced.
- No production domain/legal/provider information invented, and no Phase 4 work performed.

## M. Final Git state and preservation

Same branch and HEAD as initial inspection. Phase 3 baseline comparison confirms **all 472 original files remain present**, with only the ten listed existing frontend files changed. **All pre-existing non-frontend work, reports and Phase 2 screenshots are byte-identical.** Homepage source/components, shared navigation/footer, existing API client and backend are unchanged by Phase 3. Phase 2 homepage remains verified in the full regression suite.

The working tree intentionally remains uncommitted and includes the earlier foundation/homepage changes plus Phase 3 changes. Local disposable services are verification infrastructure, not production deployment.

## N. Change-control confirmation

**No commit. No push. No deployment. No branch reset/switch. No destructive real database operations. No production database access. No schema/migration edits. No dependency upgrades. No live credentials. No Phase 4.**
