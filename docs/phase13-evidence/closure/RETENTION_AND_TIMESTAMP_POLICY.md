# Phase13 closure: enforced retention and timestamps

## Independent signals

`GET/PUT /api/v1/technician/presence` is approved-technician owner-only. No user-ID selector, customer feed, location fields or GPS API exists in this contract. Missing row is offline. Online is an explicit willingness signal, not computed capacity, booking acceptance, routing or ETA. Explicit online choice expires in 10 minutes. Reads fail closed immediately after expiry; UI polls foreground reads every 30 seconds and never renews automatically. Offline revokes this account signal only. Booking-specific consent remains separate, with independent clear/stop controls. Input rejects undeclared fields. A profile lock serializes competing account writes. Audit contains changed field names, never GPS coordinates.

## Timestamp migration policy

Before migration 0024, capture time could be omitted and substituted with server receipt time. Existing rows therefore cannot prove device capture provenance. Migration 0024 unconditionally clears all old fixes and revokes all old booking consent; no legacy timestamp is silently grandfathered. A new explicit opt-in and foreground fix is required. Downgrade cannot restore removed coordinates/consent.

New fixes require a well-formed timezone-aware `captured_at`; absent/null/malformed/naive values are 422. Coordinates from the browser require a finite positive device timestamp. API rejects captures older than 60 seconds, more than 10 seconds in the future, or non-increasing relative to its stored fix (409). Fixes are rounded to 4 decimals with accuracy floored at 11 metres. Reads never disclose coordinates for missing or more-than-10-second-future stored capture times. Five-minute-old fixes are stale and their coordinates hidden. Idle consent expires at 15 minutes. Terminal states, reassignment/version mismatch and revoked consent clear coordinates. Each row stores only the latest fix, never a location trail.

## Scheduled cleanup (implementation, not deployment)

`PYTHONPATH=backend python -m app.workers.location_scheduler` executes immediately, then every 30 seconds until SIGINT/SIGTERM. Each transaction processes at most 100 location rows and 100 expired presence rows; backlogs drain on subsequent ticks. `--once` provides a scheduler-compatible invocation. Location cleanup locks booking before sharing and rechecks eligibility. Presence expiry uses bounded ordered `FOR UPDATE SKIP LOCKED`. Errors roll back and log a fixed non-sensitive diagnostic; the next tick retries. All read-time expiry rules apply even during worker failure/backlog. Physical purge timing depends on worker health and backlog: it is not an unconditional 30-second purge SLA.

`ops/systemd/fixnear-location-retention.service` provides the supervised long-running scheduling entry point. Operators must supply the same runtime configuration through their existing secret/service mechanism and enable/monitor the worker alongside the API. No service has been installed/enabled/deployed in production during this work. The executable scheduling loop was exercised in tests without a read triggering cleanup; PostgreSQL `--once` was also executed successfully. A worker is not a GPS tracker and makes no map/provider requests.

Location audit access records remain as prior operational audit metadata; coordinate values never enter audit entries. This worker clears location/availability state, not unrelated booking or audit retention domains.
