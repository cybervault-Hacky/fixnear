# Phase13 final verification — local closure

**Status: COMPLETED for required local acceptance. External MapTiler and real routing acceptance: BLOCKED.**

This closure follows the explicit instruction allowing absent external map/routing access to remain blocked once every local criterion passes. It is not a claim of live map, route, ETA, GPS, background-tracking, authentication-provider or production delivery acceptance. **Phase6 remains PARTIALLY COMPLETED. Phase14 was not started.**

Branch: `arena/d7c2af62-fixnear`. HEAD remains `c851a028e9494d48c60a2db042f7a7f58f5e484f`. All changes remain uncommitted. No push, deployment, `.env`/`.env.local`, live provider credential request or provider configuration was performed.

## What changed in closure

1. **Account-wide technician availability:** separate owner-only GET/PUT `/api/v1/technician/presence`, approved-technician authorization, explicit online/offline choice, ten-minute server deadline, no automatic renewal and no coordinate fields. Missing/expired state is offline. Competing writes serialize on the profile lock. The authenticated Pro workspace links to `/technician/presence`; UI explains consent, expiry and the distinction from booking sharing. Foreground status reads cannot overwrite a newer mutation. Availability is a declared willingness signal, not guaranteed capacity or an arrival prediction. It is not published as a customer location/presence feed or substituted for matching eligibility.
2. **Strict capture timestamp policy:** capture time is now mandatory and timezone-aware. Browser timestamps must be positive, finite and represent a valid date. Server rejects old, excessive-future and replayed fixes; stored missing/future fixes are hidden and invalid retained fixes cleared. No receipt-time fallback remains.
3. **Legacy policy and migration:** `0024_technician_presence` creates bounded-expiry presence state and clears all pre-contract booking fixes/consent because historical receipt-time fallback makes capture provenance unknowable. It never guesses a timestamp. Migration reset is explicitly tested with an existing consenting row/fix. Head checks, migration table expectations and health contract use 0024 consistently.
4. **Scheduled cleanup:** bounded recurring worker (`python -m app.workers.location_scheduler`), 30-second ticks, shutdown signals, retry-without-sensitive-logging, `--once`, and a supervised systemd entry point. Each tick processes at most 100 location records and 100 expired presence records. Tests execute the scheduling loop without a read triggering expiry; PostgreSQL `--once` also passed. Read-time expiry remains fail-closed if the worker is down or a backlog exists. The worker/unit is implemented and locally exercised, **not installed/enabled in production**. Physical purge timing is worker/backlog-dependent, not an unconditional 30-second SLA.
5. **Real strict-TLS acceptance:** Phase13 browser acceptance now uses HTTPS, production host-prefixed secure cookies, real BFF/API JWT verification and migrated PostgreSQL, with certificate validation enabled. A disposable trusted CA was used, not a certificate-error bypass.
6. **Guard closure:** every one of the prior 79 skipped test identities was classified as locally applicable and matched to a passing isolated profile result. Four new guarded presence cases also pass. No guard, privacy check, assertion or security policy was removed. Existing geolocation fixtures now include the required capture timestamp; an exact origin assertion derives the configured Playwright origin to permit independently isolated browser servers.

The detailed enforced rules and operational boundary are in [`RETENTION_AND_TIMESTAMP_POLICY.md`](phase13-evidence/closure/RETENTION_AND_TIMESTAMP_POLICY.md). Prior Phase13 implementation and evidence remain, with the earlier partial report preserved at [`prior-phase13-verification.md`](phase13-evidence/closure/prior-phase13-verification.md).

## Final local results

| Gate | Executed result | Evidence under `docs/phase13-evidence/closure/` |
|---|---:|---|
| Full backend with PostgreSQL enabled | **539 passed, 0 skipped** | `backend-final.txt` |
| Focused Phase13 backend | **14 passed** (included in 539, not added) | `phase13-final-focus.txt` |
| Frontend API/unit suite | **108 passed, 0 skipped** | `api-final.txt` |
| Full general browser suite | **293 passed, 83 guarded skips, 0 failed** | `browser-complete.txt`, `browser-complete.json` |
| All guarded acceptance profiles | **84 passing executions; 83 distinct guarded identities** | per-profile logs/JSON below; one unguarded overlap |
| Combined browser coverage | **376 distinct identities passed, 0 unresolved skips/failures** | `verified-counts.json`, per-profile JSON, classification |
| Strict-TLS Phase13 BFF/API/location lifecycle + presence | **5 passed** | `tls-phase13-final.txt`, `phase13-final.json` |
| TypeScript | PASS | `typecheck-final.txt` |
| ESLint | PASS | `lint-final.txt` |
| Production build | PASS with explicit local allowed hosts | `build-final.txt` |
| Ruff, Python compilation, dependency consistency | PASS | `ruff.txt`, `compile.txt`, `pip-check.txt` |
| Full and production npm audits | **0 vulnerabilities** | `npm-audit.txt`, `npm-audit-production.txt` |
| Migrations | PASS: fresh upgrade, head, model/table checks, PostgreSQL coverage, legacy reset | backend suite; migration test included |
| Scheduled worker on PostgreSQL | PASS | `worker-postgres.txt`; real scheduling-loop test in backend suite |
| Certificate verification | PASS, validation enabled | `certificate-verification.txt`; browser configs |
| Diff whitespace | PASS | `diff-check.txt` |
| Prior document preservation | **452/452 byte-identical** | `preservation-check.txt`, prior `../preserved-documents.json` |

### All 79 original guarded skips: classification and execution

Each is **APPLICABLE: execute an explicitly isolated local profile**, not an external-map/provider exemption. [`guarded-skips.json`](phase13-evidence/closure/guarded-skips.json) records all 79 original file/title/line identities, original skip annotations, profile assignment and passing evidence. All 79 were matched by exact file/title to a passing final result.

| Original suite | Original skips | Final strict-TLS profile outcome |
|---|---:|---|
| Phase2 real catalog | 1 | legacy27: **12 passed** together with Phase7 |
| Phase4 dashboard | 14 | legacy45: **35 passed** together with Phase5 |
| Phase5 technician | 20 | Included in legacy45; its 35th execution is an unguarded overlap |
| Phase6 provider-unconfigured auth/logout | 3 | auth: **3 passed** |
| Phase7 management | 11 | Included in legacy27 |
| Phase8 real matching | 6 | matching: **10 passed** together with HomePassport |
| Phase9 HomePassport | 4 | Included in matching |
| Phase9 private media acceptance | 4 | media: **4 passed** |
| Phase10 lifecycle | 4 | lifecycle: **4 passed** |
| Phase11 live notifications | 5 | notifications: **5 passed** |
| Phase12 technician jobs | 6 | acceptance: **6 passed** on fresh `acceptance_final` DB |
| Phase13 real location | 1 | Phase13 final: **5 passed**, including four new presence cases |
| **Total original skips** | **79** | **All passed** |

The general run now has 83 guard skips because four new Phase13 presence tests are intentionally isolated alongside the original 79. All 83 distinct guarded cases passed when their required profiles were enabled. Profile runs total 84 executions because legacy45 also repeats one already-passing unguarded test. Combined distinct browser identities are **293 + 83 = 376**, not 377; backend/focused/unit overlaps are not double-counted.

Evidence files: `browser-legacy45.txt`, `browser-legacy27.txt`, `browser-matching.txt`, `browser-media.txt`, `browser-lifecycle.txt`, `browser-notifications.txt`, `browser-acceptance.txt`, `browser-auth.txt`, `tls-phase13-final.txt`, and corresponding JSON files. Exact commands, flags, ports, DB isolation and reproducible test harness sources are in [`commands.md`](phase13-evidence/closure/commands.md).

## Acceptance coverage and privacy

- Booking consent remains explicitly scoped to the assigned technician and accepted active booking. Acceptance, reassignment/version changes, terminal status, pause/stop, idle expiry and admin revocation are exercised. Going online does not start sharing; going offline does not silently change independent booking consent.
- Permission denial/no GPS, explicit foreground capture, no background collection, no straight-line route/ETA, stale and replay rejection, mandatory capture time, reduced precision and coordinate-free audit remain tested. Missing, malformed, naive, non-finite and future timestamps never become trusted fixes. Old legacy rows require fresh consent after migration.
- Owner/stranger, assigned/other technician, pending-review technician, customer and admin boundaries remain enforced. Presence is owner-only, rejects extra location fields and has no arbitrary-user read endpoint. A second approved technician sees only their own offline state. Customer/admin roles receive 403. Booking strangers receive 404 and technician access to admin controls remains denied. Backend all-role security and strict-TLS customer/technician logout/replay checks pass.
- Strict-TLS browser flows exercise real persisted booking state and real authorization. Local signed test identities are a guarded offline fixture, not a live authentication provider. Private address/location is not exposed before acceptance or by presence. Admin health and authorized stop controls are exercised.
- Axe, overflow and real UI flows cover **320, 390, 768 and 1440px**, including all-role lifecycle/notifications and the new presence page. The four new presence cases verify explicit online, expiry disclosure, persistence after reload, explicit offline, WCAG 2 A/AA + 2.1 AA axe checks, and no horizontal overflow. General responsive suites cover additional widths.
- The exact-source general run used an independent scratch frontend copy so development build output could not corrupt the production TLS server. `regression-source-hashes.json` verifies 271 source/config files match the working tree. No production source, guards or assertions were substituted for that run.

## External acceptance: intentionally BLOCKED

Environment inspection found no configured MapTiler or routing-provider variable names. Repository inspection found the optional MapTiler adapter but **no configured real routing integration**. No credential was invented, solicited or written, and no external connection was represented as successful.

| External item | Status | Honest user-facing behavior |
|---|---|---|
| MapTiler configured tiles, loading, authentication rejection and provider failure | **BLOCKED: no valid configured key/access** | Unconfigured fallback remains usable and private map loading requires explicit opt-in. Valid-key/provider-auth/error acceptance was not executed. |
| Real route-derived road distance and arrival ETA | **BLOCKED: no configured integration/access** | UI explicitly states route distance and arrival ETA are unavailable. No haversine/straight-line road estimate, fabricated countdown, route or arrival promise is substituted. |
| Physical-device GPS/background behavior | **UNVERIFIED externally** | Local browser fixtures test contract behavior only. Foreground consent is required; unsupported background tracking is not claimed. |
| Phase6 live-provider delivery/authentication | **Still PARTIALLY COMPLETED** | Offline harness/unconfigured-provider tests do not close live-provider acceptance. |

These external limitations do not leave a local guarded test unexecuted: all 79 prior local guards and four new guarded tests were explicitly run. Local completion follows the user's permitted external-blocker boundary, not a claim that these providers were accepted.

## Failed attempts, corrections and preservation

The executed history is not hidden: an unconfigured production build correctly rejected absent allowed hosts; an initial regression lacked its catalog backend; one later discovery fixture omitted the newly mandatory device timestamp; the first scratch copy lacked its backend seed-file link. Each was corrected without removing assertions, and the definitive full browser run passed 293 with only the separately executed profile guards remaining.

A Phase12 attempt reused the earlier Phase13 DB. The fixture seeds new identities on launch; duplicate display names caused eligibility to select the prior technician while the browser held the new identity. Authorization correctly returned 404. The fresh `acceptance_final` DB rerun passed all six tests, with no authorization change. The failed-attempt log remains in evidence. TLS trust setup and preview-host configuration were corrected before acceptance, without bypassing certificate validation.

All closure-start documentation except this intentionally updated report was restored byte-for-byte from its snapshot after test suites generated evidence. The original **452 documents** were independently SHA256-verified against the existing preserved-document manifest. Prior Phase1–13 implementations, tests, migrations and dirty work remain; no reset or rollback was used. Scratch databases, test CA/private keys, tokens, browser traces and dependency installations were not added to Git. Only sanitized verification evidence is retained here.

**Final disposition: Phase13 local closure COMPLETED; external map/routing BLOCKED; Phase6 PARTIALLY COMPLETED; no Phase14 or deployment.**
