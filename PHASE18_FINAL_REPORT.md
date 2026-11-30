# Phase18 — Premium UI/UX, Design System & Motion Polish

**Status: PARTIALLY COMPLETE**

Session date: 2026-11-28. Implemented in the existing application, not a replacement frontend and not a production deployment.

- **Branch:** `arena/ba4a3330-fixnear`
- **HEAD/base:** `b34d9c9bbbf8acccf499d792960f70fd435cd10d`
- **No staging, commits, pushes, branch switches, resets, cleaning, stashing or deployment.**
- Phases15–17 remain **PARTIALLY COMPLETE**. Their infrastructure/business limitations are not resolved by visual polish.

## 1. Inspection and preservation

Before editing, inspected branch/HEAD, complete modified/staged/deleted/untracked status, Phase17 report, all **52 frontend page routes**, layout wrappers and shared components. Audited Tailwind, fonts, iconography and Motion usage. Recorded file hashes and ran the existing full browser suite before changing frontend source.

Existing foundation:

- Tailwind **v4**, configured through `@theme inline` in `frontend/app/globals.css`; no standalone Tailwind JS configuration.
- Locally packaged **Geist**, **Lucide** icons, existing **Motion for React** installation.
- Existing customer/technician workspaces, AdminShell, DashboardCard, headers, form fields, booking/quote/history components and marketing illustrations.
- Inconsistent inline field/button recipes, low-opacity secondary text, oversized workspace headings, non-scrolling sidebars on short screens, an unwrapped admin delivery page, repeating hero motion and missing homepage FAQ.

Preservation snapshot: `/tmp/phase18/baseline-hashes.json` covers **397** existing files. None are missing. Of **72** initially modified/untracked files, **61** remain byte-identical and **11** were intentionally extended frontend integration files. Both prior Phase16 and Phase17 reports are byte-identical. **No backend file changed during Phase18**, including payment/ledger, location sharing, authorization, business rules or migrations. No staged files.

## 2. Unified design system

Detailed contracts and usage guidance: **`docs/DESIGN_SYSTEM.md`**.

### Foundations

Preserved the brand palette: midnight `#101827`, white `#FFFFFF`, lime `#B8E986`, slate `#8995A7`. Added readable muted text `#536174`, semantic danger colors, bounded fluid page/section typography, card/popover elevation, control/card/dialog radii and documented motion durations. Retained the existing 4px Tailwind spacing scale.

Replaced low-opacity navy secondary text across shared/product components with the muted token; increased low-contrast white secondary text on dark surfaces. Slate remains available as a brand/decorative color and shared field border. Calculated contrast against white: **muted text 6.31:1**, **slate field border 3.03:1**. These are token-pair calculations, not a claim that every possible UI color combination was manually audited.

### Created or consolidated

| Component / contract | Implementation and adoption                                                                                                                         |
| -------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ui/styles.ts`       | Shared button base, variants and sizes; used by navigation Button, DashboardActionButton, existing preview notice button and notification actions   |
| `ui-field`           | Native input/select/textarea contract; used by dashboard fields, authentication form constants, HomePassport form constants and marketplace filters |
| `ui-card`            | Restrained shared surface used by DashboardCard, notifications and common feedback                                                                  |
| `Feedback.tsx`       | LoadingState/Skeleton, EmptyState, ErrorState; adopted by admin wrappers, booking loading and notifications                                         |
| `Badge.tsx`          | Explicit-text semantic badge; used by booking status and notification unread state                                                                  |
| `Dialog.tsx`         | Native top-layer modal with connected title/description, keyboard containment, focus restoration, scroll lock and busy-state Escape protection      |
| `Toast.tsx`          | Persistent, dismissible, live confirmation after a confirmed notification mutation; no premature success or auto-dismiss timer                      |
| `Tooltip.tsx`        | Supplementary focus/hover/click information with Escape dismissal; used for mandatory security preferences                                          |
| `PageEntrance.tsx`   | Restrained workspace mount entrance, shared by all three workspace shells                                                                           |
| `useDrawerFocus.ts`  | Shared focus containment/restoration and scroll lock for existing customer/technician modal navigation                                              |

Native selects remain the dropdown choice instead of adding a heavy custom listbox. FAQ uses native details/summary. Operations view switches remain correctly labeled native `aria-pressed` buttons, not incomplete ARIA tab widgets. Existing semantic tables retain their information and overflow containers, with shared workspace header/cell styling. Existing sensitive inline notices and confirmations were not removed to simplify visuals.

This is incremental consolidation: not every historical inline class recipe was migrated. Existing functional native browser confirmations remain in some older tools. No unused component library or additional animation framework was introduced. The new **`@axe-core/playwright`** dependency is development/testing only.

## 3. Routes and workflows polished

### Homepage and public discovery

- Kept the existing brand, sections and illustrations rather than replacing them with stock imagery or invented proof.
- More restrained hero scale and search surface, readable secondary text, consistent service cards and headings.
- Added server-rendered **FAQ** explaining requests, current-quote approval, technician review limits, HomePassport, support and simulated payments.
- Fixed invalid How-it-works ordered-list nesting: list items now directly belong to their list, with reveal wrappers inside.
- Homepage login and technician application CTAs now link to the existing **`/login`** and **`/signup/technician`** flows instead of claiming those implemented screens do not exist.
- Footer legal pages remain explicitly unavailable, not invented policies; no invented ratings, counts, partner logos, certification or guarantees.
- Mobile public navigation is height-bounded and scrollable on short screens, retaining its real links, Escape behavior and reduced-motion transitions.

### Customer experience

Shared shell/card/header/form/contrast improvements propagate through `/dashboard`, profile, addresses, activity, HomePassport/appliance detail, documents, warranties/detail, claims, support, reviews and notifications. Booking creation/list/detail retain their existing authenticated requests, quote approval gates, evidence authorization and status history.

- Sidebar and mobile drawer now remain usable on short viewports.
- Mobile inputs use readable 16px sizing; field errors/labels and existing validation remain.
- Booking status uses consistent explicit-text badges; quote totals have a clearer, wrapping summary surface without changing amounts, expiry or approval rules.
- Notification center has shared loading/empty/error/retry states, readable cards, persistent API-confirmed feedback and accessible preference help.
- Notification links allow only the existing booking UUID pattern or explicit support/claim/warranty destinations; arbitrary external paths are not enabled.
- Login password label no longer includes the nested Show/Hide button in its accessible name. Existing session/CSRF/login requests are unchanged.

**Truthfulness retained:** profile/addresses/activity demo data remain labeled session-only; account-linked records and unavailable APIs are not replaced with fake persisted data.

### Technician experience

Shared shell, typography, contrast, forms and navigation improve overview, profile, skills, coverage, availability, jobs, earnings, verification, API management, assigned bookings, notifications and reviews. Approval/application feedback and availability disclaimers remain visible. Assignment acceptance/decline, job progress, quote rules and private address access are unchanged. No self-approval or broader customer information access was introduced.

### Admin experience

All existing AdminShell consumers receive consistent hierarchy, readable secondary text, sticky navigation, active section context, scrollable navigation and common feedback. The previously standalone **`/admin/notification-deliveries`** route now uses AdminShell and the shared page header.

- Delivery filters/records/history remain functional and retain failure/attempt/recipient/event references.
- Delivery retry now needs explicit modal confirmation and remains audited; external channels still say simulation.
- Marketplace coverage activation/deactivation uses the shared reasoned confirmation modal, preserving idempotency, reason validation and existing APIs.
- Existing booking oversight, customers, technicians, catalog, reviews, support, HomePassport, operations and audit information is retained; no security/audit columns or operational disclaimers were hidden for appearance.

These are shared-system improvements across route families, not a claim that every authenticated record/state received a bespoke redesign or manual usability study.

## 4. Motion and cursor implementation

- Existing Motion remains the only motion library.
- Shared buttons: restrained 180–200ms interaction feedback.
- Workspace entrance: 240ms opacity/6px translation, no route exit blocking.
- Section reveals: 480ms opacity/12px translation, once per section, existing modest stagger retained.
- Navigation disclosures/drawers and confirmation/toast surfaces use short transitions. Native dialog has an entry transition; it does not add a delayed exit before closing.
- Removed forced smooth document scrolling and the continuously floating hero estimate. Existing explicitly user-triggered search scrolling retains its reduced-motion alternative.
- Reduced-motion CSS makes reveal/entrance content immediately visible and removes transforms; server/client initial attributes stay identical.

**Regression caught and fixed:** the first full Phase18 run found a reduced-motion hydration mismatch from conditional initial Motion attributes. Replaced it with stable SSR attributes and a reduced-motion CSS override. The original hydration-error assertion was preserved; the final full suite passes that scenario.

The existing custom cursor is now a direct-positioned, pointer-events-none link/button halo only. It never hides the native cursor, uses no trailing spring, disappears while selecting or using form fields, and is disabled for touch/coarse pointers and reduced motion. Native text selection/input behavior is retained.

## 5. Responsive and accessibility verification

New `e2e/phase18-design.spec.ts`: **26 tests**, all passing in the final full suite and production targeted run.

- Viewports: **320×740**, **390×844**, **430×932**, **768×1024**, **1280×800**, **1920×1080**.
- At each viewport, checks nine representative routes for horizontal document overflow and readable visible fields: home, login, profile, technician management, operations, delivery monitoring, new booking, documents and support.
- **12 automated axe scans**: six representative routes at **390px and 1440px**, WCAG 2 A/AA + 2.1 AA tags. **0 violations in each tested final state.**
- Keyboard checks: FAQ toggle; customer/technician drawer focus containment, Escape and focus return; admin disclosure Escape/focus; modal confirmation/Tab containment/cancel-without-write; notification confirmation/failure behavior and tooltip dismissal.
- Cursor/form/reduced-motion check; existing reduced-motion/browser assertions retained.

Before changes, a six-route 390px axe sample found **18 contrast nodes plus 6 list/list-item nodes** across four routes. The same sampled routes report zero violations afterward. This is a specific automated sample, not universal WCAG certification.

No manual screen-reader audit, real-device lab, all-authenticated-state accessibility audit or exhaustive zoom/high-contrast-mode study was completed. Forced-colors focus styles exist, but do not constitute a full assistive-technology validation.

## 6. Actual performance measurements

Production `next build` and `next start`, homepage `http://127.0.0.1:3000/`, **Lighthouse 13.6.0**, temporary **Chromium 158**, headless with software-rendering/no-sandbox flags. No simultaneous browser suite ran during measurements. Normal motion was enabled; no test fixture was used to hide backend errors.

The backend/auth service is not configured in this frontend preview. The service catalog request returns **503**, with the existing honest guide fallback; Lighthouse records that network console error. Measurements are local synthetic lab results, not production RUM or evidence of real-device performance.

| Production homepage run | Performance | Accessibility | Best Practices |     SEO |
| ----------------------- | ----------: | ------------: | -------------: | ------: |
| Initial mobile          |          81 |           100 |             96 |     100 |
| Initial desktop         |          73 |           100 |             96 |     100 |
| Final mobile            |      **89** |       **100** |         **96** | **100** |
| Final desktop           |      **71** |       **100** |         **96** | **100** |

Final runs followed the last field-border contrast adjustment and rebuild. Both sets are reported rather than selecting only favorable scores; no causal performance improvement is inferred from score variation.

| Final metric             | Mobile | Desktop |
| ------------------------ | -----: | ------: |
| First Contentful Paint   |   1.0s |    0.3s |
| Largest Contentful Paint |   3.4s |    0.8s |
| Total Blocking Time      |  200ms |   940ms |
| Cumulative Layout Shift  |      0 |   0.002 |
| Speed Index              |   1.2s |    0.8s |

Mobile uses Lighthouse simulated mobile throttling/4× CPU slowdown; desktop uses its desktop preset/1× CPU. The **Performance 90+ target is not achieved**. Blocking time and mobile LCP remain optimization work; the report does not excuse them or claim all routes meet performance budgets. Lighthouse also reports a service-category visible-label/accessibility-name advisory despite its 100 Accessibility score. No pre-change Lighthouse measurement was taken, so no measured speedup over baseline is claimed.

Performance work delivered: removed continuous hero/spring cursor work, retained local fonts and existing lightweight illustrations, server-rendered FAQ, avoided a new animation/UI runtime, and kept component entrances transform/opacity-based. No unnecessary architecture replacement or large new media assets were added. Noncritical client code splitting and per-route bundle-budget optimization remain limited.

## 7. Functional regression and exact test results

| Check                                                    | Result                                                                                              |
| -------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| **Before edits:** full Chromium, UTC, development server | **208 passed / 7 failed**, 4.8m                                                                     |
| First Phase18 full Chromium run                          | **231 passed / 8 failed**; one newly introduced reduced-motion hydration failure subsequently fixed |
| Final full Chromium, UTC, development server             | **234 passed / 7 failed**, 5.1m; same seven failing scenarios as baseline                           |
| Final production targeted Chromium, Asia/Kolkata         | **45 passed / 0 failed**, 51.0s: homepage 10 + media 4 + marketplace 5 + Phase18 26                 |
| Phase18 automated axe subset                             | **12 scans passed**, zero violations in sampled states; included above, not extra tests             |
| Frontend API, UTC                                        | **71 passed / 0 failed / 0 skipped**                                                                |
| Full existing backend suite, UTC                         | **310 passed**, 1 Starlette/httpx deprecation warning, 96.13s                                       |
| TypeScript `npm run typecheck`                           | PASS                                                                                                |
| ESLint `npm run lint`                                    | PASS                                                                                                |
| Prettier `npm run format:check`                          | PASS                                                                                                |
| Production `npm run build` with explicit host allowlist  | PASS, including final field-border change                                                           |
| Backend `ruff check .`, backend cwd                      | PASS                                                                                                |
| Backend `python -m compileall -q app migrations tests`   | PASS                                                                                                |
| `git diff --check`                                       | PASS                                                                                                |

The full suite ran on the final functional revision. Afterward, a single shared field-border token was darkened to meet 3:1 against white; rebuilt and repeated all **45 production targeted tests** on that final CSS. No application logic changed after the full run.

Chromium was available via temporary `@sparticuz/chromium`; executable `/tmp/chromium`, required `LD_LIBRARY_PATH=/tmp/al2023/lib`. No browser tests were skipped due to missing Chromium.

### Retained pre-existing browser failures

1. Manual location discovery: outdated `Find eligible technicians` selector; UI says `Find service areas`.
2. Granted geolocation discovery: same outdated search-button selector.
3. Unavailable geolocation fallback: same outdated search-button selector.
4. Customer booking/cancellation: strict request audit lacks existing customer `technician-location` fixture.
5. Quote rejection/revision/approval: strict request audit lacks existing customer/technician sharing fixtures.
6. Technician assignment/ETA/inspection: strict request audit lacks existing technician `location-sharing` fixture.
7. Admin assignment/visit/history: baseline failed to reach the detail heading; final run reaches visit update but fails the obsolete `#admin-booking-main` selector (actual shared shell uses `#admin-main`). Scenario remains failing; not represented as fixed.

No tests were deleted, skipped or weakened to obtain a green suite. The old homepage test for disabled/preview-only account CTAs was **updated to assert the intentionally changed real navigation**, route destination, heading and required/password fields. It remains one test and now exercises the implemented login/application screens. The existing seven failing tests were left intact.

Auth/session/CSRF behavior is covered by existing frontend API/backend tests, not a newly provisioned live identity environment. Media upload/download and marketplace browser checks use fixtures; existing backend tests exercise their persisted rules. The failing browser workflows above mean a clean end-to-end authenticated application claim is not justified.

## 8. Remaining limitations and status decision

**PARTIALLY COMPLETE**, because:

- Seven baseline browser scenarios still fail, even though no additional failing scenario remains after fixing the Phase18 hydration regression.
- Lighthouse Performance is below 90; no all-route performance budget or real-user measurement exists.
- Automated accessibility is limited to representative states; manual assistive-technology and exhaustive authenticated-state testing remain.
- Some old inline form/control recipes, native confirmations and screen-specific layouts still need incremental consolidation. Shared-system polish is broad, but not every workflow state was independently redesigned.
- The local preview has no configured live backend/auth integration. Backend errors remain visible, not replaced with invented records. Legal pages remain explicitly unpublished.
- Phase15–17 notification/media/operations limitations and earlier financial/location limitations remain unchanged. No real financial execution, expanded private-location access, external notification delivery or production readiness is claimed.

Local production preview is bound to `0.0.0.0:3000` with explicit local/Arena host allowlisting. It is a sandbox preview only, not a deployment.

## 9. Evidence paths

Ephemeral validation artifacts, deliberately outside Git:

- `/tmp/phase18/status-before.txt`, `baseline-hashes.json`, `phase18-changed-files.txt`
- `/tmp/phase18/browser-before.log`, `browser-after.log`, `browser-final.log`
- `/tmp/phase18/production-browser-final.log`, `backend.log`, `api-final.log`
- `/tmp/phase18/typecheck-final.log`, `lint-final.log`, `prettier-final.log`, `build-final.log`
- `/tmp/phase18/axe-before.json`, `axe-after.json`
- `/tmp/phase18/lighthouse-mobile.json`, `lighthouse-desktop.json`, `lighthouse-mobile-final.json`, `lighthouse-desktop-final.json`
- `/tmp/phase18/home-before.png`, `home-after.png`, `home-desktop.png` (inspection screenshots, not product imagery)

## 10. Complete working-tree status

Includes preserved Phase16/17 work and Phase18 changes. No staged files.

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
 M frontend/tests/backend-api.test.mjs
?? PHASE16_FINAL_REPORT.md
?? PHASE17_FINAL_REPORT.md
?? PHASE18_FINAL_REPORT.md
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
?? docs/DESIGN_SYSTEM.md
?? docs/PRIVATE_MEDIA.md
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
?? frontend/features/admin/components/MarketplaceOperationsPage.tsx
?? frontend/features/bookings/components/BookingMedia.tsx
?? frontend/features/bookings/components/BookingOperationsTools.tsx
?? frontend/features/home/FaqSection.tsx
?? frontend/lib/api/media.ts
```
