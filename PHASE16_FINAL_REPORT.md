# FIXNEAR Phase 16 — PARTIALLY COMPLETE

Private cloud-storage interfaces, secure local uploads and media management foundation.

**Not production-ready. No live storage provider, public bucket, cloud credential or deployment.**
The local/test HomePassport and booking-evidence workflow is operational and tested. Phase 16
is **PARTIALLY COMPLETE**, not COMPLETE: the full browser regression run is not green, real
PostgreSQL/provider concurrency has not been verified, and the production hardening and
unsupported product workflows listed below remain outstanding. Phase 15 is still incomplete.

## 1. Implemented features

- Extended existing HomePassport documents and booking attachments instead of rebuilding them.
- Private byte-store interface; local development adapter and deterministic isolated memory adapter.
- Authenticated, resource-scoped intent → controlled byte upload → server validation → checksum
  confirmation → available lifecycle. Atomic single-use token reservation, hashed tokens,
  expiring intents, exclusive writes, server-generated opaque keys and duplicate-key indexes.
- Input-size/format policy, bounded streaming readers, file-signature checks, safe filename and
  extension normalization, image dimension/pixel limits, pixel-only PNG encoding removing EXIF/GPS,
  rejection of animated images, executable/spoofed formats and conservative active-PDF checks.
- Deterministic test-scanner interface and quarantine states. Suspicious upload contents are
  discarded; state/provider marker deny retrieval. **Not production malware scanning.**
- Separate original/stored SHA-256 checksums; confirmation rereads stored content. Availability and
  confirmation audit commit together. Expired confirmations, repeated PUT/confirm and missing objects
  fail. Durable receiving state and final conditional update prevent interrupted uploads becoming available.
- Short-lived, purpose/object/user-bound download grants; every GET requires an active authorized
  account and rechecks state/integrity. Always attachment, sanitized filename, nosniff, sandbox CSP,
  private/no-store. No permanent public URL, key, credential or token in a URL.
- Owner soft deletion, evidence-scoped admin deletion with required reason, active-claim/booking
  retention protection, receiving-state deletion protection, explicit purge metadata and opt-in bounded,
  idempotent cleanup with provider-failure recovery. No scheduled production cleanup was enabled.
- Narrow binary upload/download BFF extension without weakening HttpOnly sessions, CSRF, Origin,
  host checks or existing backend role/account/rate-limit enforcement.
- Vault progress/validation/confirmed-success/retry/download/delete/loading/empty states; appliance
  photo linkage; customer booking uploads, technician/admin evidence inspection and claim-admin downloads.
- Safe environment examples and detailed [architecture, API, lifecycle, privacy, retention and setup](docs/PRIVATE_MEDIA.md).

## 2. New and modified database models

Modified **ApplianceDocument (`appliance_documents`)** and **BookingAttachment (`booking_attachments`)**,
sharing the new `PrivateMediaMetadata` mixin. **No duplicate document table and no new database table.**

Added sanitized filename, detected MIME, normalized extension, stored/source checksum hashes,
upload-token hash, intent expiry, scan/retention status, updated/deleted/purge timestamps. Existing
UUIDs, private provider/key, original filename, size, owner/uploader and resource foreign keys remain.
Document uploader is the immutable authenticated owner; booking uploader uses the existing explicit
`uploaded_by_user_id`. Lifecycle adds receiving/validated/available/rejected/quarantined/deleted while
retaining legacy pending_upload/uploaded/failed. Unique provider/key and lifecycle-cleanup indexes added;
existing ownership/resource indexes preserved. Existing OperationsAuditEvent is reused for media actions.

## 3. Migration results

- Added `0016_private_media`, parent `0015_notification_delivery`.
- SQLite full-chain upgrade to head and downgrade to base **passed** in automated tests.
- Phase 16 seeded legacy-document upgrade/downgrade/re-upgrade preservation test **passed**;
  ownership/IDs/original metadata/keys preserved and no document/attachment FK-check violations.
- All **5 migration tests passed**, included in each full backend run.
- Legacy uploaded rows deliberately remain unvalidated/unavailable. Downgrade removes new metadata
  and maps available/validated to uploaded, other new states to failed; it is not a safe production
  application rollback without shutting down access/reviewing quarantined/deleted records.
- **Important discovered baseline issue:** the historical SQLite migration chain already has six
  services→service_categories FK-check violations before Phase 16. The test records that baseline and
  verifies Phase 16 does not change it. The whole legacy database is **not** claimed FK-clean.
- PostgreSQL offline upgrade SQL and Phase 16 downgrade SQL generated successfully. **No PostgreSQL runtime verification.**
- Duplicate legacy provider/key registrations would stop index creation for investigation, not be silently deleted.

## 4. Upload and download API routes

Backend prefix `/api/v1`; browser prefix `/api/backend/v1`.

Existing resource-authorized intents now support private local storage:

- `POST /customer/homepassport/documents/upload-intents`
- `POST /customer/homepassport/appliances/{appliance_id}/photo-intent`
- `POST /customer/bookings/{booking_id}/attachments/upload-intents`

New reusable routes, `{kind}=documents|attachments`:

- `PUT /media/{kind}/{id}/content` — bounded octet-stream, active owner and X-Upload-Token.
- `POST /media/{kind}/{id}/confirm` — JSON original-file checksum; available only after server verification.
- `POST /media/{kind}/{id}/download-authorization` — short-lived scoped grant.
- `GET /media/{kind}/{id}/content` — active authorized session plus X-Download-Token, safe attachment.
- `DELETE /media/{kind}/{id}` — owner soft deletion where retention permits.
- `POST /media/{kind}/{id}/admin-delete` — scoped admin evidence access, reason, audit, no retention bypass.
- `GET /media/bookings/{booking_id}/attachments` — authorized evidence metadata, latest 100 maximum.

Existing `DELETE /customer/homepassport/documents/{id}` now soft-deletes instead of discarding the
row even when storage deletion fails. Existing owner document list and admin claim-evidence list
exclude deleted records and do not expose storage keys. Downloads are always private; no provider URL returned.

## 5. Frontend routes updated

- `/dashboard/documents` — complete local document workflow through BFF; formats/10 MiB guidance,
  real byte progress followed by validation state, success only after confirmation, safe retry,
  download and confirmation-based deletion.
- `/dashboard/homepassport/[applianceId]` — private photo/document vault link preselecting the appliance,
  normalized available-state display and confirmed photo presence; no permanent image URL.
- `/bookings/[bookingId]` — customer evidence upload, private download and eligible deletion.
- `/technician/bookings/[bookingId]` — assigned/approved relationship-scoped read-only evidence controls.
- `/admin/bookings/[bookingId]` — private booking evidence inspection.
- Existing admin HomePassport claim-inspection screen — available evidence downloads.
- Existing catch-all BFF — octet-stream only on exact media content PUT; PNG/PDF attachment responses
  only on exact GET; all other APIs keep JSON/1 MB limit. Media PUT has a 10 MiB hard ceiling.

No decorative buttons or collection added for unsupported profile, support or technician-verification documents.

## 6. Storage adapters implemented / verification level

| Component                                | Actual status                                                                                                           |
| ---------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Private local filesystem                 | Implemented, temporary-directory unit tests and authenticated local-storage API lifecycle verified; no web/static mount |
| Deterministic memory store               | Implemented, isolated test injection, duplicate/not-found/quarantine/delete tests                                       |
| S3-compatible private storage            | **Protocol/interface only**, no SDK, credentials, provider calls or verified signed provider URLs                       |
| Cloudinary private image transformations | **Protocol/interface only**, no calls, transformations or public image delivery; not used for private PDFs              |
| Malware scanner                          | Protocol plus **deterministic test implementation only**, no production malware guarantee                               |
| Private download authorization           | Implemented local application grant plus authenticated BFF delivery; no verified cloud signed URL integration           |
| Cleanup                                  | Explicit opt-in callable job interface, tested local recovery/idempotence; no scheduler/deployment                      |

Runtime defaults to disabled. Local storage is enabled only for development/test environment with
explicit deterministic-scanner selection and a sufficiently long local signing secret. Production
configuration cannot activate the deterministic local flow. No runtime memory-provider switch exists.

## 7. Security and authorization verification

**44 new media tests** cover complete lifecycle, local API and adapter operation, cross-customer/
cross-technician denial, no arbitrary admin personal-vault browsing, assigned-approved technician
booking access, approval revocation, admin claim evidence and restricted deletion, ownership/type
parameter rejection, expired/reused/wrong intents, user/object/expiry-bound grants, tampering,
checksum mismatch, executable/spoofed files, active PDF checks, path traversal and symlinks,
unsafe filenames, image formats/dimensions/EXIF, upload limits, missing configuration/objects,
provider failure, interrupted/receiving recovery, soft deletion, cleanup failure/retry, transaction
rollback, intent quota, expired unconfirmed object cleanup and in-flight deletion denial.

Seven additional BFF Node tests cover scoped binary forwarding, HttpOnly-session credential source,
CSRF/Origin/cross-site enforcement, body ceiling, unchanged JSON-only arbitrary routes, safe download
headers and rejection of executable/inline responses. Existing auth/security tests also run in full.
Unsupported technician identity documents cannot be requested through the document schema; no such
product records/endpoints were introduced. This is not a claim of production penetration/concurrency testing.

Baseline UTC warranty-test failures were caused by process-local `date.today()` fixtures differing from
server Asia/Kolkata service dates near midnight. The fixtures now use existing `service_today()`;
business warranty logic was not altered. Legacy deletion expectation now checks retained soft-delete
metadata instead of immediate provider deletion. Booking browser fixtures recognize the new evidence list.

## 8. Exact backend/frontend test counts and checks

| Command / scope                                               | Final observed result                                                               |
| ------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| Backend full pytest, `TZ=UTC`                                 | **268 passed**, one existing Starlette/httpx deprecation warning                    |
| Backend full pytest, `TZ=Asia/Kolkata`                        | **268 passed**, same warning                                                        |
| New media-focused tests (included above)                      | **44 passed**                                                                       |
| Database migration tests (included above)                     | **5 passed**                                                                        |
| Frontend API Node tests, `TZ=UTC`                             | **69 passed**, 0 failed/skipped                                                     |
| Frontend API Node tests, `TZ=Asia/Kolkata`                    | **69 passed**, 0 failed/skipped                                                     |
| New vault Chromium tests, UTC                                 | **4 passed** (also included in full browser suite)                                  |
| New vault Chromium tests, Asia/Kolkata                        | **4 passed**                                                                        |
| Latest full Chromium regression suite, UTC                    | **203 passed, 7 failed** (210 total), **NOT GREEN**                                 |
| Ruff `check .` from backend                                   | Passed                                                                              |
| Python compileall app/migrations/tests                        | Passed                                                                              |
| Newly added Python files Ruff format check                    | Passed                                                                              |
| Whole-backend Ruff format check                               | **Not clean: 73 existing files would be reformatted**; no unrelated bulk formatting |
| TypeScript `tsc --noEmit`                                     | Passed                                                                              |
| ESLint                                                        | Passed                                                                              |
| Frontend Prettier check                                       | Passed                                                                              |
| Production frontend build (`FIXNEAR_ALLOWED_HOSTS=localhost`) | Passed; local build only, **not deployment**                                        |
| Git diff whitespace check                                     | Passed                                                                              |

Counts are per run, not added across timezones. Temporary test/build logs and generated browser traces
are not tracked. Browser code uses real Chromium locally, with API mocks; real session end-to-end
Next→FastAPI/provider interoperability remains unverified. Backend API ownership and filesystem tests
are real local FastAPI/SQLite/filesystem tests, not cloud tests.

## 9. PostgreSQL runtime

**Not tested.** PostgreSQL-compatible offline DDL generated, but no PostgreSQL service or live
migration/locking/concurrency verification was available. SQLite verification is not substituted for it.

## 10. Browser E2E execution and unresolved failures

**Executed.** A Chromium binary was obtained as an npm test dependency into `/tmp`, not added to Git
or application dependencies. Its bundled shared libraries were extracted locally. Browser launch used
no-sandbox/headless software rendering in the sandbox; web security was **not** disabled. Existing
host validation was preserved with explicit local port authorities, not wildcard/bypass configuration.
Initial media browser attempt failed due missing port-qualified allowed hosts; corrected in the test
server environment, after which all four new vault tests passed in both timezones.

Initial full browser run: 201 passed / 9 failed. After extending booking test fixtures only for the
new media-list request, latest full run: **203 passed / 7 failed**. Remaining failures:

1. Location discovery manual area/list/schematic-map mobile test — stale/missing search-control locator.
2. Granted geolocation discovery test — expected UI element not found.
3. Unavailable geolocation/manual-PIN test — missing search-control locator.
4. Customer booking create/review/cancel regression — existing technician-location requests unhandled by fixture.
5. Quote rejection/revision/approval regression — customer technician-location and technician location-sharing requests unhandled by fixture.
6. Technician accept/ETA/inspection regression — location-sharing requests unhandled by fixture.
7. Admin assignment/visit/history regression — expected `#admin-booking-main` locator missing.

No change to Phase 14 location-sharing implementation or production auth was made to make these pass.
An untouched full-browser baseline was not executed, so these failures are **not asserted proven
pre-existing**; regression-clean acceptance cannot be certified. Customer/technician dashboard layout,
mobile and other existing browser coverage did execute as part of the 203 passing tests. Full-browser
suite was run in UTC; timezone-sensitive backend/API suites and targeted media browser tests ran in both zones.

## 11. External storage provider contact

**None.** No S3/Cloudinary/cloud storage upload, public bucket, real provider credentials or live malware
service. Package registries were used for local test dependencies, not storage integration. All uploaded
bytes in tests are synthetic in memory or temporary local directories. No deployment, commit or push.

## 12. Remaining blockers / limits

- Seven unresolved full-browser regressions prevent COMPLETE status. Add accurate preexisting
  location-discovery/sharing fixtures/locators in their own reviewed scope and rerun a green suite.
- No real PostgreSQL migration/concurrency/runtime verification; historical SQLite service/category
  seed FK violations need separate investigation, not an unrelated migration rewrite here.
- Approved S3/Cloudinary implementations, private-bucket/access/encryption/key policy, provider failures,
  signed-provider URL behavior and operational monitoring/reconciliation remain unimplemented/unverified.
- Production malware scanning/content-disarm service is absent. PDF checks are conservative signature/
  token checks, not a full PDF parser or guarantee against compressed/obfuscated active content.
- No thumbnails/image-delivery transformations, production streaming/multipart, distributed quotas,
  object-store backups or provider lifecycle automation. Local uploads buffer at most 10 MiB per request;
  production concurrency/resource budgets and stronger quota reservations need verification.
- Cleanup is callable/opt-in, not a scheduler; production multi-worker locking/reconciliation/crash tests
  and legally/operationally approved per-category retention are required. Local grace is not a legal period.
- Technician/customer profile media, certificates and support attachments were assessed but have no
  existing file model/product support and remain disabled. No technician verification/government-ID
  collection is introduced. Future implementations need resource-specific authorization/privacy design.
- No full real-session Next-to-FastAPI browser integration; vault E2E uses API mocks. Booking-media UI
  has API/security tests and smoke coverage, not a dedicated full upload/download browser lifecycle test.
- Existing HomePassport listing behavior is retained; production pagination/quota/observability review
  and authorized audit/retention operations remain necessary before real-volume use.
- Whole-backend formatting remains preexisting noncompliance. Phase 15 and earlier incomplete phases
  are not reclassified as complete by this work.

## 13. Exact branch and HEAD

- Branch: `arena/ba4a3330-fixnear`
- HEAD: `b34d9c9bbbf8acccf499d792960f70fd435cd10d`
- Same branch/HEAD as inspection. **No staging, commits, pushes, branch switching or deployment.**
- Initial working tree was clean; all final changes belong to this implementation. No deleted files.

## 14. Full working-tree status

Final `git status --short --untracked-files=all` is recorded below. No staged files.

```text
 M .env.example
 M .gitignore
 M README.md
 M backend/app/api/v1/__init__.py
 M backend/app/core/config.py
 M backend/app/models/booking_management.py
 M backend/app/models/homepassport.py
 M backend/app/schemas/homepassport.py
 M backend/app/services/booking_management.py
 M backend/app/services/booking_storage.py
 M backend/app/services/document_storage.py
 M backend/app/services/homepassport.py
 M backend/migrations/README.md
 M backend/requirements.txt
 M backend/tests/test_database_migrations.py
 M backend/tests/test_homepassport.py
 M frontend/.env.example
 M frontend/app/api/backend/[...path]/route.ts
 M frontend/e2e/phase8-bookings.spec.ts
 M frontend/features/bookings/components/AdminBookingDetailPage.tsx
 M frontend/features/bookings/components/CustomerBookingDetailPage.tsx
 M frontend/features/bookings/components/TechnicianBookingDetailPage.tsx
 M frontend/features/homepassport/components/AdminHomePassportPage.tsx
 M frontend/features/homepassport/components/ApplianceDetailPage.tsx
 M frontend/features/homepassport/components/DocumentsPage.tsx
 M frontend/lib/api/client.ts
 M frontend/lib/api/homepassport.ts
 M frontend/tests/backend-api.test.mjs
?? PHASE16_FINAL_REPORT.md
?? backend/app/api/v1/media.py
?? backend/app/models/media.py
?? backend/app/services/media_providers.py
?? backend/app/services/media_validation.py
?? backend/app/services/private_media.py
?? backend/migrations/versions/0016_private_media.py
?? backend/tests/test_booking_media.py
?? backend/tests/test_private_media.py
?? docs/PRIVATE_MEDIA.md
?? frontend/e2e/phase16-media.spec.ts
?? frontend/features/bookings/components/BookingMedia.tsx
?? frontend/lib/api/media.ts
```
