# The 63 previously skipped legacy browser tests

All 63 were applicable regression checks behind intentional opt-in guards. None was classified obsolete, unrelated or still environment-blocked. Each guard remained intact; each case was actually run and passed. Original source lines below refer to the preceding report’s inventory.

## phase2-homepage.spec.ts — 1 passed

Exact original skip reason: `Requires an explicitly configured disposable local catalog backend`

- Line 133: **actual local BFF reaches FastAPI catalog and search without interception** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).

## phase4-dashboard.spec.ts — 14 passed

Exact original skip reason: `Requires explicitly enabled disposable local JWT/PostgreSQL fixture server`

- Line 29: **real isolated customer dashboard at 320px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real isolated customer dashboard at 360px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real isolated customer dashboard at 390px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real isolated customer dashboard at 430px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real isolated customer dashboard at 768px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real isolated customer dashboard at 1024px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real isolated customer dashboard at 1440px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 71: **real anonymous, invalid and expired sessions cannot read dashboard data** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 88: **real technician session cannot read customer workspace** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 88: **real admin session cannot read customer workspace** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 99: **real cross-customer isolation ignores browser customer IDs and hides sensitive fields** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 88: **real mixed session cannot read customer workspace** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 126: **real empty customer has honest zeroes and registration navigation** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 148: **real customer navigation reaches existing bookings, records, account and catalog** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).

## phase5-technician.spec.ts — 20 passed

Exact original skip reason: `Requires isolated JWT and disposable PostgreSQL integration server`

- Line 29: **real professional workspace at 320px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real professional workspace at 360px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real professional workspace at 390px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real professional workspace at 430px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real professional workspace at 768px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real professional workspace at 1024px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 29: **real professional workspace at 1440px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 81: **anonymous access safely redirects to login** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 86: **customer cannot read professional records** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 86: **admin cannot read professional records** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 86: **mixed cannot read professional records** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 86: **technician_inactive cannot read professional records** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 86: **invalid cannot read professional records** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 86: **expired cannot read professional records** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 97: **explicit mixed technician grant follows authoritative membership policy** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 108: **second professional sees only own incomplete and empty profile** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 137: **retry after server failure never substitutes samples** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 154: **malformed response is rejected at the API boundary** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 165: **loading state waits for real records** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).
- Line 182: **real management mutations persist and refresh the professional home** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy45final.log`).

## phase6-auth.spec.ts — 3 passed

Exact original skip reason: `Requires explicit provider-unconfigured local TLS environment`

- Line 60: **unconfigured provider never reports login or recovery success** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy6final.log`).

Exact original skip reason: `Requires local TLS proxy and real isolated auth database`

- Line 92: **real TLS customer logout clears cookies and blocks bearer replay despite absent provider** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy6final.log`).
- Line 92: **real TLS technician logout clears cookies and blocks bearer replay despite absent provider** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy6final.log`).

## phase7-management.spec.ts — 11 passed

Exact original skip reason: `Requires guarded disposable Phase 7 API/JWT harness`

- Line 49: **@phase7 admin catalog and queue fit 320px with accessible controls** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 49: **@phase7 admin catalog and queue fit 390px with accessible controls** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 49: **@phase7 admin catalog and queue fit 768px with accessible controls** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 49: **@phase7 admin catalog and queue fit 1440px with accessible controls** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 79: **@phase7 admin creates edits activates and deactivates real catalog records with audit** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 144: **@phase7 unavailable catalog and queue retry without substituting fixtures** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 170: **@phase7 customer cannot modify the catalog or read admin dossiers** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 170: **@phase7 technician cannot modify the catalog or read admin dossiers** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 170: **@phase7 technician_inactive cannot modify the catalog or read admin dossiers** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 188: **@phase7 real applicant submission admin review suspension and reactivation** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).
- Line 275: **@phase7 queue pagination and review history controls request bounded pages** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy27.log`).

## phase8-real-matching.spec.ts — 6 passed

Exact original skip reason: `Requires disposable migrated Phase8 harness`

- Line 129: **@phase8 real booking review matching decline accept privacy and axe at 320px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).
- Line 129: **@phase8 real booking review matching decline accept privacy and axe at 390px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).
- Line 129: **@phase8 real booking review matching decline accept privacy and axe at 768px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).
- Line 129: **@phase8 real booking review matching decline accept privacy and axe at 1440px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).
- Line 275: **@phase8 real concurrent BFF accepts same booking** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).
- Line 275: **@phase8 real concurrent BFF accepts overlapping bookings** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).

## phase9-acceptance.spec.ts — 4 passed

Exact original skip reason: `Requires guarded real local DB and filesystem storage`

- Line 70: **@phase9 closure real booking repair private filesystem documents and selectors 320px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy9closure.log`).
- Line 70: **@phase9 closure real booking repair private filesystem documents and selectors 390px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy9closure.log`).
- Line 70: **@phase9 closure real booking repair private filesystem documents and selectors 768px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy9closure.log`).
- Line 70: **@phase9 closure real booking repair private filesystem documents and selectors 1440px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy9closure.log`).

## phase9-homepassport.spec.ts — 4 passed

Exact original skip reason: `Requires guarded migrated disposable local API`

- Line 14: **@phase9 real household appliance seller warranty and private history at 320px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).
- Line 14: **@phase9 real household appliance seller warranty and private history at 390px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).
- Line 14: **@phase9 real household appliance seller warranty and private history at 768px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).
- Line 14: **@phase9 real household appliance seller warranty and private history at 1440px** — classification: **intentionally opt-in / applicable**; outcome: **PASSED** (`legacy89.log`).

