# Phase 16 — private media foundation

## Inspection and preservation

The implementation started from a clean checkout on `arena/ba4a3330-fixnear`, HEAD
`b34d9c9bbbf8acccf499d792960f70fd435cd10d`. The older branch name in the request
is not the current session branch. Both Phase 15 reports were read; Phase 15 remains
incomplete. No reset, clean, stash, branch switch, staging, commits, pushes or deployment.
Payment/ledger and location-sharing implementation files were not modified.

Existing functionality: `appliance_documents` holds HomePassport document metadata,
resource ownership is checked when creating intents, appliance photo-intent delegates
to document creation, and `booking_attachments` already exists with an owner-checked
intent. Both storage dependencies returned `None`, so uploads returned 503. Document
UI attempted a direct PUT but had no confirmation/download endpoint. Deletion used to
hard-delete metadata even if object deletion failed. The BFF allowed only JSON/1 MB.
Existing account status/role dependencies, audit tables, migration conventions and
CSRF/Origin/host policy are reused, not replaced.

### Assessed workflows

| Workflow                                                                                      | Existing model/product support                                   | This phase                                                                                                               |
| --------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| Appliance photo                                                                               | Existing photo intent and ApplianceDocument type `photo`         | Upload via appliance's vault link; normalized image, confirmation, private download; `has_photo` only after confirmation |
| Purchase/service invoice, warranty certificate, repair report, parts receipt, supporting file | Existing document types and appliance/warranty/claim/booking FKs | Complete local workflow, owner access, admin claim-evidence inspection                                                   |
| Booking problem photos / repair evidence                                                      | Existing BookingAttachment and customer intent                   | Same pipeline; customer uploads, assigned approved technician/admin reads; no arbitrary technician uploads               |
| Technician profile image, skills certificates                                                 | No existing file model/UI                                        | Assessed, not enabled; would need resource-specific model, consent and product design                                    |
| Technician verification documents                                                             | Reviews intentionally store no documents/ID numbers              | NOT introduced; no government IDs, fake reviews, or sensitive document collection                                        |
| Customer profile image                                                                        | No existing file model/UI                                        | Not enabled; no decorative upload control                                                                                |
| Support complaint/evidence attachments                                                        | Tickets/messages have no attachment model                        | Not enabled; future ticket-scoped authorization and retention design required                                            |

Unsupported types cannot be selected through a generic resource/category endpoint.
The document type schema forbids verification/government-ID types and extra ownership
parameters. This is not a new generic document table or arbitrary attachment service.

## Architecture

- `models/media.py`: reusable columns mixed into **existing** ApplianceDocument and
  BookingAttachment; no duplicate media table. Object ID is the existing UUID. Document
  uploader is its immutable owner (creation always uses authenticated actor), booking
  uploader is `uploaded_by_user_id`. Resource FKs remain authoritative.
- `media_providers.py`: provider-independent private byte store (store/retrieve/inspect/
  quarantine/delete). Local adapter is verified with temporary files and authenticated
  API tests; memory adapter is deterministic and injected by tests, never a runtime mode.
- `PrivateS3Storage`: **interface only**, no SDK, implementation, signed provider URL,
  provider credentials or cloud verification. Require private bucket policy, encryption,
  approved endpoint, bounded IO and signed GET verification before implementing.
- `PrivateCloudinaryImages`: **interface only** for authenticated images and optional safe
  thumbnails. Not selected for invoices/warranties/PDFs. No public delivery URLs.
- `media_validation.py`: signature checks, image limits/re-encoding and scanner Protocol.
- `private_media.py`: ownership/role checks, single-use intents, short-lived user-bound
  download grants, retention, deletion and bounded recoverable cleanup; existing
  OperationsAuditEvent records file IDs/actions, not keys, tokens, content or filenames.
- `api/v1/media.py`: authenticated controlled byte upload, confirmation and private delivery.
- Existing HomePassport/booking storage interfaces bridge to the secure local adapter.

No local directory is mounted as static content. Directory permissions are 0700, files
0600; exclusive object creation prevents overwrite. Keys are random server-generated
32-character hex identifiers, validated on every adapter operation. Filenames are never
paths. Local IO rejects symlinks using `O_NOFOLLOW` (Linux development adapter); the
API operating-system user and directory ancestors must be trusted. Cloud integration,
distributed streaming and platform-specific filesystem support are future work.

## Local setup (no external provider)

1. Install backend requirements (includes Pillow), frontend dependencies, and upgrade
   Alembic to head using the normal local database configuration.
2. Set backend `APP_ENV=development`, `STORAGE_PROVIDER=local`,
   `STORAGE_SCANNER_MODE=deterministic`, and an absolute `STORAGE_LOCAL_DIRECTORY`
   dedicated to this API user and outside every web root. The default absolute path is
   repository-root `.private-media` (Git-ignored). An explicitly relative configured
   path resolves against the API working directory; use an absolute path to avoid ambiguity.
3. Generate a **local-only**, uncommitted `STORAGE_DOWNLOAD_SECRET` of at least 32 characters,
   for example with `python -c 'import secrets; print(secrets.token_urlsafe(48))'`.
   Do not reuse an auth JWT key. Do not paste this value into logs/chat/source control.
4. Configure `FIXNEAR_API_BASE_URL=http://localhost:8000` in the frontend server environment
   (or the actual backend port), then run the existing authenticated local app. Browser
   code uses relative `/api/backend/v1/...` routes, never a browser-facing localhost API URL.
5. Visit `/dashboard/documents`, an appliance's Documents section, or a booking detail.
   The existing real active account/session/role is required; no demo auth bypass was added.

Disabled is the default. Missing scanner selection, unsupported provider, production
`APP_ENV`, absent/short download secret, or an inaccessible local directory disables the
adapter. Existing intent endpoints fail closed with 503; no apparent success is returned.
The deterministic scanner is **not production malware scanning**, even if it says test_clean.

### Configuration

See root `.env.example` for every storage setting. Hard service/BFF ceiling is 10 MiB;
`STORAGE_MAX_BYTES` can lower it. JPEG/PNG/WebP/PDF are the only schema-supported inputs;
`STORAGE_ALLOWED_MIME_TYPES` can narrow them, not enable executable types. One file per
intent/request. Default intent TTL is 300 seconds (30–900), grant TTL 60 (10–300), image
limit 20 million pixels / 8192 per axis. Pending-intent cap is 20 per actor/table; existing
global/network rate limits still apply. The pending cap is defensive, not a distributed
storage quota reservation; production quota/concurrency testing remains necessary.

## Upload lifecycle and API

All backend paths below are under `/api/v1`, browser calls under `/api/backend/v1`.

1. `POST /customer/homepassport/documents/upload-intents` — existing typed request,
   optional owned appliance/warranty/claim/booking associations. Or existing
   `POST /customer/homepassport/appliances/{id}/photo-intent` (image-only), or
   `POST /customer/bookings/{id}/attachments/upload-intents` (customer-owned booking).
   Backend creates ID/key and `pending_upload` row, stores **only a hash** of the token,
   expiry, safe placeholder filename, owner and resource links. Response includes a
   relative controlled upload URL, required headers, and expiry; never an internal key.
2. `PUT /media/{kind}/{id}/content`, `kind=documents|attachments`, octet-stream body,
   `X-Upload-Token` header. Active session/ownership is still mandatory. Atomic conditional
   update durably consumes the token (`receiving`) before reading bytes. Wrong, expired,
   already reserved or completed intents fail (409). A browser disconnect cannot make the
   token reusable. Deletion during receiving is rejected, and upload finalization uses a second conditional state/expiry update. Upload-start audit and reservation commit are intentional recovery
   boundaries, not part of a transaction spanning the entire HTTP stream.
3. Bounded reader enforces intended size and configured ceiling even without Content-Length.
   Scanner checks original bytes; signatures and actual image dimensions/formats are
   checked, not filename or browser Content-Type. Pixel-only PNG re-encoding removes EXIF,
   GPS, comments, profiles and trailing bytes. Animated/multipage images are rejected.
   CPU/image work and local byte writes use the threadpool, not the async event loop.
   Stored size can differ from original intent size. Original-byte and normalized-byte
   SHA-256 values are distinct, persisted server-side. Success here is only `uploaded`.
4. `POST /media/{kind}/{id}/confirm`, JSON `{ "checksum_sha256": "<original file SHA-256>" }`.
   Client hash must match server original hash. Backend rereads the stored object and
   confirms size, stored checksum, scan/signature validity and normalization stability.
   Only then does it record `validated` and `available` in one transaction with audit.
   Confirming before upload, after intent expiry, or re-confirming a completed object fails (409).
5. Validation errors become `rejected`; suspicious data, active/malformed PDF checks,
   checksum mismatches or integrity tampering become `quarantined`. Suspicious upload
   **contents are discarded**, not retained unnecessarily; quarantine metadata/provider
   marker deny retrieval. Partial provider/DB failures leave durable `receiving` rows for
   cleanup, never availability. A failed confirmation transaction rolls back availability
   and audit together. Retry creates a new intent; it cannot reuse the original PUT token.

Filename normalization is ASCII and extension follows the detected normalized format.
JPEG/WebP become PNG; PDFs retain PDF. Identical bytes in two separately authorized files
are allowed; duplicate registration of the same provider/key is prevented by unique DB
index, single-use state and exclusive object creation. Never provide user-chosen keys.

### Download and resource authorization

- `POST /media/{kind}/{id}/download-authorization`: active actor and resource permission
  on an `available` object. Returns a short-lived JWT and relative download path, not a
  permanent/public URL. Purpose, object, kind, user and expiry are bound to the grant.
- `GET /media/{kind}/{id}/content`, `X-Download-Token: <grant>`: repeats active-user,
  resource and state checks, verifies grant and actual stored checksum, records audit.
  No grant in URL/query string; grants do not replace the session. Revoked roles,
  reassignment, deleted/quarantined state or expiry deny subsequent access. A grant is
  short-lived/reusable within its TTL; **upload** intents, not download grants, are single-use.
- Customer: own vault files and own uploaded booking evidence only.
- Technician: only evidence for their currently assigned booking, while approved; no
  customer HomePassport vault access, even if its document happens to reference a booking.
- Admin: claim-linked document evidence and booking evidence; no unrestricted personal
  customer vault browsing. There is no verification-document collection/download endpoint.
- Unknown and inaccessible objects return the same safe 404, without private metadata.
  No keys/provider configuration/secrets are serialized into file listings.
- `GET /media/bookings/{booking_id}/attachments`: similarly authorized bounded evidence
  list, at most 100 latest records, with provider availability; no provider keys.

Delivery is **always attachment**, including PDFs/images. Safe filename, correct detected
Content-Type, nosniff, sandbox CSP, no-referrer and private/no-store are set and narrowly
preserved by the BFF. The client uses the server's sanitized download filename/extension.
No active document is rendered inline. PDF signature and active-token screening is
conservative, **not a full parser/content-disarm sandbox**, and may reject legitimate PDFs;
compressed/obfuscated hostile PDF structures are not guaranteed detectable. Production
requires a real malware/content-security service, isolated resource limits and review.

### BFF and UI

Host validation, HttpOnly access-cookie forwarding, CSRF and Origin checks are unchanged.
Only `PUT v1/media/{documents|attachments}/{UUID}/content` accepts octet-stream up to 10 MiB;
other APIs remain JSON/1 MB. Upload/download tokens are forwarded only on the exact scoped
content route. The BFF accepts binary download responses only as attachment PNG/PDF,
strips provider headers/cookies, and never forwards browser-supplied Bearer tokens.

Vault UI includes format/size guidance, picker, progress, validating state, server-confirmed
success, recoverable retry, download, deletion confirmation, loading and empty/error states.
Booking evidence uses the same helper, with customer uploads and read-only assigned-
technician/admin inspection. Appliance links preselect appliance/photo; admin claim evidence
has private download controls. No decorative controls were added to unsupported workflows.
Four Chromium tests exercise vault desktop/mobile, invalid selection, failed upload/retry,
confirmation-before-success, download, deletion and disabled storage with mocked API responses.
They are **not** a live Next-to-FastAPI authenticated integration test; API authorization,
local storage and BFF protections are separately exercised by backend and Node tests.

## Retention, deletion and recovery

Policy is operational and association-based, with no invented legal retention periods:

| Category                                         | Policy                                                                                              |
| ------------------------------------------------ | --------------------------------------------------------------------------------------------------- |
| Appliance photos / unlinked supporting documents | Retain until owner deletion; private development grace before purge                                 |
| Invoice / warranty / report / claim evidence     | Retain until authorized deletion; evidence referenced by a nonclosed/nonrejected claim is protected |
| Booking problem / repair / completion evidence   | Retain while booking is active; deletion only once completed/cancelled                              |
| Quarantined files                                | Review hold, no automatic purge of review-held metadata                                             |
| Abandoned intents / interrupted uploads          | Expire, reject and become cleanup candidates; active-business protection still applies              |
| Unsupported identity/support/profile documents   | No collection or retention introduced                                                               |

`DELETE /customer/homepassport/documents/{id}` remains supported but is now **soft deletion**.
Also `DELETE /media/{kind}/{id}` is owner-authorized; `POST /media/{kind}/{id}/admin-delete`
requires an admin, already-authorized evidence scope, and 10–500 character reason. Admin
cannot bypass active-business protection. Deletion revokes access immediately and records
timestamps/retention/audit; appliance photo presence is cleared when appropriate.

No scheduler is installed. For a controlled local job, explicitly set
`STORAGE_CLEANUP_ENABLED=true`, obtain the configured SecureMediaStorage and a database
Session, then invoke `app.services.private_media.cleanup(session, storage, limit=100)`.
The default configured grace (86400 seconds) is **only a local operational delay**, not a
legal period. Category-specific production retention must be approved operationally and
legally before any real documents are accepted.

Cleanup rejects expired `pending_upload`/`receiving`/unconfirmed `uploaded`, then purges only registered keys in
`pending_purge` with eligible lifecycle/time/provider, rechecking active references. Delete
is idempotent; provider failure leaves metadata retryable. If a process dies after object
deletion but before metadata commit, the next delete tolerates a missing object. It never
lists/deletes arbitrary storage prefixes or unrelated files. Concurrent production cleanup,
DB/OS crash durability and provider reconciliation need real PostgreSQL/provider verification.
There is intentionally no broad orphan sweeper; keep the DB registered row for every intent.

## Migration and verification limitations

`0016_private_media` extends both existing tables with normalized metadata, scan/retention,
hashes, expiry/update/deletion/purge timestamps, lifecycle constraints, unique provider/key
and cleanup indexes. Existing rows/IDs/ownership/FKs remain; legacy `uploaded` rows stay
unavailable until a separately reviewed re-upload, because old bytes lack validation.
Downgrade preserves original business metadata/keys, maps available/validated to uploaded,
other new states to failed, and drops Phase 16-only columns/indexes. Downgrade necessarily
loses new security metadata; do not run an old application against a production vault without
an access shutdown and migration review. Duplicate preexisting provider/key registrations
would cause the unique-index migration to fail for operator investigation, never silent dedup.

SQLite full-chain upgrade/downgrade and Phase 16 seeded row preservation/re-upgrade tests run.
The historical migration chain already has six service→category FK-check violations in
SQLite; the new test records that baseline and verifies it is unchanged, with no document
or attachment violations. This is not a claim that the entire legacy chain has clean FKs.
PostgreSQL **offline SQL** generation succeeds for upgrade and Phase 16 downgrade; no real
PostgreSQL server/concurrency/runtime test was available. See PHASE16_FINAL_REPORT.md for
exact final counts, full-browser failures and outstanding production blockers.
