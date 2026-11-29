# Alembic migrations

The application migrations create the external-auth identity mapping, application roles, customer/technician profiles, the service catalog, private technician-management tables, and Phase 8 customer bookings with ordered event history, PriceLock quote versions, attachment metadata, and mutation-idempotency records. Role/status changes, technician verification decisions, privileged catalog mutations, assignment, booking-state changes, quote decisions, cancellation, escalation, and quote revisions retain actor-linked audit history. Alembic reads `ALEMBIC_DATABASE_URL` (preferred for migrations) or `DATABASE_URL` from server-side environment settings; credentials must never be stored in this directory. Migration `0004_booking_pricelock` does not configure live object storage or payment processing; the attachment-storage adapter must remain unset until a separately reviewed provider integration is configured. Migration revision `0006_homepassport` (`0006_homepassport.py`) adds HomePassport appliances, verified/customer-reported service history, replaced parts, warranty records and server-computed claim state, warranty claims with append-only history, maintenance reminders, document metadata (storage provider/key are never exposed), and HomePassport audit events; it also adds the optional `appliances` link on bookings. It contains no seeded customer data. Migration revision `0005_location_visits` (`0005_location_discovery_visits.py`) adds optional private address/booking coordinates, opt-in technician-entered approximate coverage centers, visit status/ETA records, and append-only audit entries for exact location reads. It contains no seeded addresses or coordinates. The map is a non-live schematic; no external mapping provider, map tiles, geocoder, routing, or live tracking is configured. Keep external provider configuration disabled until privacy, key restrictions, tile attribution, data-processing terms, and an explicit provider selection have been reviewed.

Run from `backend/` after the database URL has been configured in a secure local environment:

```sh
alembic upgrade head
```

Run migrations against an isolated development/staging database first. Production migrations must be a controlled one-off deployment step, not an application-startup hook.

Migration `0008_technician_phone` adds a nullable private E.164 technician phone field. Upgrade and downgrade should be reviewed and tested on an isolated database before any controlled deployment.

## Phase 16 private media

`0016_private_media` extends `appliance_documents` and `booking_attachments`; it does not
create duplicate document records. Adds lifecycle/security metadata, private provider/key
uniqueness and cleanup indexes. Phase16 originally tested SQLite batch operations and
PostgreSQL offline SQL only; later local PostgreSQL runtime verification is summarized below.
Upgrade preserves existing rows as unvalidated, not available.
Downgrade preserves original rows/keys and maps new lifecycle states to legacy uploaded/failed,
but removes new security metadata. See `../../docs/PRIVATE_MEDIA.md` for preservation caveats and the
unchanged historical SQLite services/category FK-check issues. Never use a downgrade as a
way to bypass file quarantine or resurrect deleted files in an older application.

## Phase19 real PostgreSQL finding — historical evidence

The following paragraph records the original Phase19 outcome before the Phase20 repair;
it is retained as historical evidence, not the current migration status.

A disposable PostgreSQL 17.6 instance rejects historical `0007_operations` because
`operations_audit_events.is_internal BOOLEAN DEFAULT 0` uses an integer default.
Fresh head migration rolls back; an incremental upgrade from 0006 also fails and
retains 0006. Prefix 0006→0005→0006 was exercised successfully; full head deployment
and later rollback are NOT verified. Historical revisions have not been edited.
A new revision cannot repair a failure before it is reached: obtain explicit approval
for a reviewed compatibility/bootstrap repair and rerun the full chain. Never stamp
past the failure, disable constraints or deploy via `Base.metadata.create_all()`.
See `../../docs/DATABASE_BACKUP_AND_RECOVERY.md`. Current-model PostgreSQL concurrency
tests are separate, opt-in isolated-schema evidence, not migration certification.

## Phase20–22 verified local status — head 0018

Phase20 resolved the fresh-install blocker through the explicitly documented historical
compatibility exception: only 0007's Boolean default changed from `sa.text("0")` to
`sa.false()`. Revision IDs/dependencies, column type/nullability and stored true/false
values are unchanged. Forward revision `0018_operations_boolean_default`, parent 0017,
normalizes the same default for already-versioned installations; it does not rerun 0007
or update existing rows. All other original migration files remain unchanged. See
[the compatibility decision and installation/recovery classes](../../docs/MIGRATION_COMPATIBILITY.md).

Actual disposable local PostgreSQL 17.6 verification covered the full 0001–0018 chain,
upgrades from 0001/0006/0016/0017 and current head, preserved records/defaults/FKs/indexes,
failed-DDL rollback/retry, safe 0018 downgrade/reupgrade, an empty disposable whole-chain
downgrade/reupgrade, and application startup on migrated schemas. Independent-session
races also ran against genuinely migrated schemas; model-created-schema tests remain
supplementary evidence. See [Phase20 verification](../../docs/POSTGRESQL_VERIFICATION.md).
Phase21 completed a real isolated dump/restore drill, and Phase22 reverified migration,
concurrency and restore coverage in UTC and Asia/Kolkata; see
[restore evidence](../../docs/BACKUP_RESTORE_VERIFICATION.md) and the
[Phase22 report](../../PHASE22_FINAL_REPORT.md). No such checks were rerun for this clarification.

These results do not certify a hosted database, production grants/TLS/pooler, backups or
staging deployment. Before an existing-database upgrade, inspect actual installed
history/schema drift, obtain a verified backup and qualified-owner approval, and follow
the compatibility/recovery guidance. Never stamp over failures, disable constraints or
substitute model creation. 0018 downgrade deliberately retains the valid false default;
older destructive downgrades are not a routine rollback plan, and 0017 refuses to erase
populated operational-notification/refund-review history. Preserve the original phase
reports as historical records rather than retroactively reclassifying their outcomes.
