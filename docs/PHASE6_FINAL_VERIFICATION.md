# Phase 6 — Authentication, registration and role management

## Final status: PARTIALLY COMPLETED

Date: 2026-11-30 UTC.

**The application-side changes pass local verification. Live identity-provider integration is blocked from verification.** Supabase is connected to the conversation, but its `list_projects` result contained an empty project list. There are no runtime Supabase credentials/configuration in this workspace. No project, key, provider account or delivery service was created as a workaround.

This phase is not declared complete: actual customer/technician registration, email verification/delivery, recovery delivery, refresh rotation and external-provider revocation have not been exercised against a real configured provider. There are also explicit limitations for legacy tokens lacking a signed session reference and global password-reset invalidation, described below. No fake authentication, OTP, email/SMS delivery or verification approval substitutes for these blockers.

## Finalization re-audit and fresh verification

The sections below this addendum retain the original Phase 6 implementation and evidence narrative. **The counts in this addendum were freshly rerun for finalization**, not copied from that historical run. Status remains **PARTIALLY COMPLETED**; this is not deployment authorization.

### Live integration blockers reconfirmed

- Supabase connector discovery succeeded but `list_projects` returned **zero projects** (request ID `3a7ade56-0d56-4a61-9f31-7027af016b27`). No project, key, account or provider configuration was created/modified.
- A presence-only audit found no runtime auth/deployment/database variables; only root/frontend `.env.example` files exist. No credential-bearing env file is tracked. Root, frontend and backend credential env paths remain ignored.
- No owner-selected project URL/public key, issuer/JWKS, approved hosted app environment, authorized email test identities/mailbox or delivery configuration is available. Therefore no genuine provider signup/login/verification/recovery/email receipt/refresh reuse/provider revocation or live key-rotation test was attempted or reported as passing.
- Public pages can build without provider settings; that is intentional, **not proof of a configured authentication service**. Next build/start automatically checks host policy; its full production-shape validator remains a separate required release/pre-start gate. Backend production construction automatically validates its own production shape. Both gates are offline configuration checks, not live acceptance.

### Finalization changes

1. Created **[SUPABASE_SETUP_GUIDE.md](SUPABASE_SETUP_GUIDE.md)** with actual code-only OTP settings, signing-key/issuer/audience/JWKS requirements, exact existing env names and service destinations, safe owner entry instructions, precise landing URL limitations, SMTP/authorized-mailbox requirements, local commands, live acceptance checklist and troubleshooting. **No link callback exists**; adding a redirect entry does not implement one. No service-role variable was introduced.
2. Added security/setup pointers to root and frontend env examples without populating credentials.
3. Added four production-config regression cases: absent, empty and whitespace-only allowed-host rejection, plus synthetic legacy service-role JWT rejection with no credential leakage in validation errors. The key is an isolated test fixture, not a credential.
4. Corrected the production runbook's stale readiness head from 0018 to **0019_auth_sessions_language**, with revocation retention guidance. No migration was changed or applied to a remote database.
5. Re-inspected JWT signature/algorithm/issuer/audience/expiry/not-before/session reference validation, provisioning uniqueness and authoritative roles/status, refresh cookie exchange and local/provider logout outcomes. No architecture rewrite or security relaxation was necessary/introduced. Provider-specific semantics remain unverified.

### Fresh executed results

| Check | Finalization result | Evidence/classification |
|---|---|---|
| Full backend suite | **447 passed**, zero failures/skips; existing Starlette deprecation warning | `phase6-evidence/finalization/backend-rerun.log`; isolated unit/API/JWT and real disposable PostgreSQL tests |
| Frontend API/auth/config suite | **95 passed**, zero failures/skips | `phase6-evidence/finalization/frontend.log`; includes four new config cases; provider responses are isolated contracts, not live delivery |
| Full browser suite | **326 passed**, zero failures/skips | `phase6-evidence/finalization/browser.log`; local Chromium, real local FastAPI/PostgreSQL and signed offline JWTs for protected integration; isolated route fixtures elsewhere |
| ESLint / strict TypeScript | Passed | `frontend.log` |
| Next production build | Passed | `frontend.log`; explicit loopback build host allowlist, not live provider configuration |
| Ruff / Python compilation / pip dependency consistency | Passed | `static.log`; compilation is silent on success |
| Alembic heads | One head: `0019_auth_sessions_language` | `static.log` |
| Disposable browser DB migration | Fresh base → 0019 passed | `migrations.log`; local Unix-socket PostgreSQL only |
| PostgreSQL migrations, concurrency, dump/restore | Passed within all 447 backend tests | Full PostgreSQL opt-in enabled; no skipped database subset |
| Whitespace | `git diff --check` passed | `static.log`; rerun after documentation changes |
| Actual provider/mailbox acceptance | **BLOCKED / NOT EXECUTED** | No accessible project/configuration/authorized mailbox |
| Physical Android / deployment / global JWT revocation | **NOT VERIFIED / NOT PERFORMED** | No claim inferred from emulation, build or local logout |

**Setup failure disclosed:** the first backend invocation selected a new disposable database name before creating it: 424 passed and 23 PostgreSQL connection setup errors (`database does not exist`). `backend.log` preserves that attempt. Created the intended fresh local test database and reran the **entire** suite: 447 passed. No test/assertion was removed, skipped or weakened. This was not an application-auth failure.

### Fresh browser isolation and reproducibility

A separate fresh local `fixnear_test_phase6_finalize_browser` PostgreSQL database was migrated to 0019, then the guarded `tests.support.phase6_server` harness seeded dedicated fixtures and generated a new ephemeral RS256 signing key and temporary token file. Earlier browser tokens were already revoked; they were not reused. Only remote JWKS retrieval is replaced in that harness; backend signatures, claims, DB authorization and persistent session replay denial run normally. This proves **local signed-token behavior**, not Supabase signing-key access, refresh rotation or global revocation.

The test Next server used the existing server-only API target `https://localhost:8444`, exact auth Origin `https://localhost:3443`, explicit host allowlist and controlled loopback TLS proxy. Cookies retained their secure behavior. Servers bind `0.0.0.0`; browser-facing application API requests stay same-origin. This isolated harness is not a production entry point. Provider credentials remain absent, so unavailable-provider auth checks truthfully return failure.

Backend command (repository root, fresh database created first):

```sh
FIXNEAR_TEST_POSTGRES_URL="postgresql+psycopg:///fixnear_test_phase6_finalization?host=$(cat /tmp/fixnear-phase1-pg-root)/socket&port=55432" \
FIXNEAR_TEST_PG_BIN="$PWD/.venv/lib/python3.11/site-packages/pgserver/pginstall/bin" \
.venv/bin/python -m pytest -q backend/tests
```

Browser command (from `frontend/`, isolated servers already running):

```sh
LD_LIBRARY_PATH=/tmp/al2023/lib \
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium \
PLAYWRIGHT_CHROMIUM_ARGS='--no-sandbox --disable-dev-shm-usage --use-gl=angle --use-angle=swiftshader' \
FIXNEAR_E2E_REAL_CATALOG=1 FIXNEAR_E2E_REAL_DASHBOARD=1 \
FIXNEAR_E2E_REAL_TECHNICIAN=1 FIXNEAR_E2E_REAL_AUTH=1 \
FIXNEAR_PHASE4_TOKEN_FILE=/tmp/fixnear-phase6-finalization/tokens.json \
FIXNEAR_PHASE5_TOKEN_FILE=/tmp/fixnear-phase6-finalization/tokens.json \
FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase6-finalization/tokens.json \
npm run test:e2e -- --workers=2
```

The `REAL_*` flags enable actual **local application API** integration, not a real Supabase project. Temporary token material is not copied to the repository or evidence. Browser tests also exercise explicitly labeled legacy/demo pages; their passing does not certify a production data source. Seven-viewport auth screenshots were regenerated by the suite; the baseline comparison found no screenshot byte changes this finalization. No physical-device claim is made.

### Preservation and remaining owner action

Reconfirmed the authorized branch and unchanged HEAD before edits. Saved a fresh **596-file** baseline before finalization. No baseline file was deleted; only this report, the two env examples, production deployment runbook and production-config test changed. New deliverables/evidence are additive. Earlier dirty implementation files and Phase 1–6 tests were preserved. No branch switch/reset/clean/stash, commit, push, deploy, remote database mutation, project creation or Phase 7 work occurred.

The owner must select/authorize a real isolated project and mailbox, configure its actual settings securely using the setup guide, and execute the live acceptance checklist. **Do not paste credentials into this conversation.** Local implementation verification cannot close that external dependency. Persistent local logout blocks same signed session references; legacy no-session-ID tokens remain exact-token-only, expired-access/refresh-only logout can be incomplete, and password recovery/provider logout is not proof of immediate global historical JWT invalidation. Keep these limitations explicit until genuinely tested and, where required, separately implemented.

## 1. Initial repository inspection

- Repository: `cybervault-Hacky/fixnear`, `/home/user/fixnear`.
- Current authorized branch: `arena/7d337823-fixnear`.
- Initial and final HEAD: `691538b43f42a326912d4fde683275ba655e0269`.
- Initial working tree was dirty: **46 modified tracked files and 84 untracked files**, counted individually rather than as collapsed directory entries.
- Inventoried **540 initial nonignored files** by SHA-256 before Phase 6 edits. Inventory: `/tmp/fixnear-phase6-baseline.json`.
- Reviewed the Phase 1–5 verification reports and compared their claims/limitations to the actual code. Earlier reports correctly identified live-provider verification as unverified; the presence of BFF auth handlers did not mean a live identity service was configured or logout replay prevention had been implemented.
- Inspected auth/session/signup/logout/recovery/resend/verification route handlers; login/signup/verify/recovery forms; customer/technician dashboards; API/BFF origin, host and CSRF policies; FastAPI bearer dependencies, JWT verifier, role/account dependencies and provisioning; user/profile/role/audit/technician models; existing migrations; auth and database tests; frontend API, browser and security suites.

The initial full modified/untracked file lists, final affected-file list and preservation comparison are persisted in `docs/phase6-evidence/working-tree-audit.json`.

No reset, clean, stash, checkout, branch switch, commit, push, merge or destructive cleanup was used.

## 2. Authentication architecture discovered and retained

### Identity boundary

The established architecture is:

1. Browser submits credentials/codes to fixed Next.js auth route handlers.
2. Next exchanges credentials with Supabase Auth server-side.
3. Provider access/refresh credentials go only into server-managed HttpOnly cookies, not JavaScript storage.
4. Browser application requests use the existing `/api/backend/v1/...` BFF.
5. FastAPI independently verifies asymmetric JWT signature, issuer, audience and expiry through the existing JWKS verifier.
6. Application account status, role grants and ownership are resolved from PostgreSQL, not browser/provider role metadata.

The existing implementation already contains real provider HTTP adapters for signup, password login, email-code verification, resend, recovery, password update, session validation/refresh and logout. It also contains the actual protected account provisioning and technician application flows. These were **extended, not replaced with a second auth system**.

### Existing security properties reused

- Supabase JWKS verification allows RS256/ES256, validates signing-key algorithm and required claims, and never maps JWT role metadata into application permissions.
- Unique `(auth_issuer, auth_subject)` database mapping; no automatic email-based account merge/linking.
- Idempotent profile provisioning, identity uniqueness, nested savepoint conflict recovery and user-row locking.
- Fixed backend customer/technician provisioning paths; arbitrary role/status fields forbidden by request contracts; no public admin provisioning path.
- Server-owned active/pending/suspended/disabled account lifecycle and append-only role/status audit events.
- Approved-technician dependency for operational booking access; registration alone cannot approve a professional.
- Secure production `__Host-` cookies, HttpOnly, path `/`, no Domain, Strict SameSite for auth cookies, bounded expiry and private/no-store responses.
- Existing constant-time double-submit CSRF checks and exact Origin validation for state-changing auth handlers; existing BFF same-origin/host policy and body limits.
- Shared fail-closed backend auth-attempt rate gate, with provider/network failure handling. It charges the BFF network peer rather than trusting spoofable browser forwarded addresses.
- Existing refresh-token exchange sets the provider-returned rotated refresh credential. Provider-invalid refresh responses clear cookies; transient failures do not manufacture a session.
- Safe customer/technician return allowlists and admin navigation precedence from earlier phases.

### Concrete gaps found

1. Logout cleared local cookies but ignored provider response/failure and had no durable FixNear access-token/session replay block.
2. There was no visible real-product sign-out action in the customer/Pro navigation.
3. Technician onboarding did not require or persist English/Hindi/Marathi language choice.
4. Several provider 429 responses could be normalized into conditional delivery messaging rather than a throttle error.
5. Password recovery cleanup ignored external logout failure without telling the caller/UI.
6. Auth forms needed small duplicate-submit, network-feedback and touch-target improvements; login recovery/setup links visually ran together.
7. Provider configuration, delivery templates and live session/revocation semantics were not available to verify.

## 3. Implemented changes

### A. Durable application-session logout

Added **`POST /api/v1/auth/logout`**. It requires genuine bearer verification, accepts no caller-selected account/session/role, and idempotently records a hashed signed session reference.

- `VerifiedIdentity` now carries an internal `session_key`, derived only after successful cryptographic validation.
- With a valid signed Supabase `session_id` UUID, the hash is scoped to issuer + canonical identity subject + session ID. JWT rotation within that same session produces the same key.
- Malformed signed session IDs are rejected. Signed anonymous-provider identities (`is_anonymous: true`) are rejected rather than being permitted to self-provision a privileged application persona.
- For existing valid tokens without `session_id`, the verifier derives a hash scoped to that exact token. This supports exact-bearer replay rejection without fabricating a provider session; its limitation is explicit below.
- New `auth_session_revocations` stores only a 64-character hash and revocation timestamp. No raw JWT, refresh token, OTP, email, password or raw provider session ID is persisted.
- Every normal account/role/ownership resolution checks the durable revocation store. Self-service provisioning checks it too, so a revoked token cannot regain access by reprovisioning.
- Logout itself permits repeated requests from the same still-valid signed token, including partially provisioned identities. It does not grant account access and does not require a role merely to sign out.
- Concurrent identical revocations use a primary-key constraint/savepoint recovery. Database failure is not reported as a successful revocation.
- New provider sessions have different signed session references and are not accidentally blocked by a prior session's logout.
- Revocation is database-backed, not a per-process memory list. Existing app account suspension and role checks remain independent and authoritative.

### B. Honest BFF logout and real controls

The existing `/api/auth/logout` handler now:

1. Performs the unchanged Origin/CSRF checks.
2. Attempts durable FixNear revocation **before** contacting the identity provider.
3. Attempts the real provider logout when configuration/access credential is available.
4. Clears access, refresh and CSRF cookies even when revocation fails.
5. Returns 204 only when the required revocations were confirmed (or there were no credentials to revoke).
6. Returns 503 with bounded `logout_incomplete`, `localRevoked`, `providerRevoked` and `cookiesCleared` status when full revocation could not be confirmed. No tokens/provider response body are returned.

Added a reusable real `LogoutButton` in customer and Pro desktop/mobile navigation. It obtains a CSRF token even from a provider-unavailable session response, so provider downtime does not prevent an attempt at durable local revocation. It redirects with `location.replace` to public login feedback after cookie clearing; failures before a verified logout remain visible and retryable. It does not merely hide dashboard content.

The login page honestly distinguishes signed-out feedback from incomplete external revocation. A missing/expired access credential with only a refresh credential cannot be claimed fully revoked by this implementation; that returns incomplete rather than false success.

### C. Technician language and onboarding

- Technician signup requires an explicit preferred-language choice: **English (`en`), Hindi (`hi`) or Marathi (`mr`)**. There is no invented default preference.
- The existing complete technician-application request now requires this field on the backend; missing, null and unsupported values are rejected.
- The choice travels with the existing noncredential interrupted-onboarding draft, then is committed with the actual verified-identity application transaction.
- Existing professionals receive **NULL**, not an assumed English preference, during migration.
- The private technician profile response and existing authorized profile PATCH support this preference. The existing real management form displays/saves it, so interrupted/existing accounts can choose it through the actual backend.
- Preference-only changes do not reset professional verification or self-approve an applicant. Changes to reviewed professional details retain the existing reset/review policy.
- Registration remains pending authorized review. Language choice, registration and catalog selection do not produce operational approval.
- Existing languages are not translated and no Phase 50 framework was introduced.

### D. Provider/error and form hardening

- Signup/resend/recovery return real provider throttles as 429, not conditional successful delivery feedback. Provider authorization/configuration-style failures and server errors return unavailable.
- Anti-enumeration behavior for ordinary duplicate/unknown-address provider results remains generic.
- Password reset still performs its real provider exchange/update server-side; its response now reports whether cleanup of the recovery provider session was confirmed. The UI distinguishes an actual successful password update with unconfirmed cleanup from complete cleanup. No recovery token is exposed to JavaScript.
- Added duplicate-submit guards to login/signup/verification/resend/retry/recovery handlers alongside existing busy/disabled states.
- Technician catalog-load failure is surfaced honestly; no fallback services were added.
- Successful customer provisioning removes the no-longer-needed onboarding draft. Drafts contain no password, OTP or auth token; existing browser-tab-only professional/contact draft behavior remains documented.
- Improved auth link/checkbox target sizing and login recovery/setup link separation. Removed a vague unsupported support instruction in favor of the existing actual interrupted-setup retry destination.

## 4. Role policy and account lifecycle

No arbitrary role behavior was changed.

| Identity/account | Authoritative behavior |
|---|---|
| Customer | Customer permissions only, subject to existing owner checks |
| Technician without approval | Private onboarding/account access; operational booking actions denied |
| Approved technician | Existing assigned-work authorization applies |
| Admin only | Does not inherit technician/customer permissions |
| Explicit mixed technician grant | Preserved existing technician grant-membership policy; own records only |
| Mixed customer home | Existing Phase 4 customer-only workspace policy remains unchanged |
| Suspended/disabled/pending app account | Existing active-account dependency denies protected account operations |
| Revoked signed session | Protected account/provisioning access denied with 401 even before JWT expiry |
| JWT containing a role claim | Does not grant database permissions |
| Signed anonymous-provider identity | Rejected by verifier |

Customer/technician registration still uses fixed backend policies, not an arbitrary browser role value. Public callers can apply as technicians through the established process but cannot self-approve, set admin privileges or bypass active-account/operational rules. Existing role/status changes remain auditable using the original audit model and admin authorization.

## 5. Provider configuration and real integration status

### Observed facts

- Supabase connector: enabled.
- Read-only discovery: `list_projects` returned `items: []`.
- No runtime `SUPABASE_*`, `DATABASE_*`, `FIXNEAR_*` or auth configuration variables were present in the agent command environment at audit.
- Workspace env filenames were examples only; no live credential file was installed.
- Outbound sandbox networking is restricted to the platform's allowed package/GitHub hosts. No live Supabase Auth endpoint was contacted for registration, sign-in, verification, recovery or revocation.
- No Supabase project/config/key/database mutation was requested or performed.

### Required external configuration/verification

Before live acceptance, an authorized isolated nonproduction provider/project and approved configuration must supply, outside chat/source control:

1. Server-only `SUPABASE_URL` and public/publishable-compatible `SUPABASE_ANON_KEY`; never a service-role/secret key in browser code.
2. Backend `SUPABASE_JWKS_URL`, `SUPABASE_JWT_ISSUER` and correct `SUPABASE_JWT_AUDIENCE`, with supported asymmetric signing keys. Confirm actual JWKS rotation and issuer/audience claims.
3. HTTPS `FRONTEND_URL`, exact allowed hosts, existing BFF backend URL and trusted-proxy settings appropriate to the real ingress. Forwarded headers may be trusted only when the ingress overwrites them.
4. Email confirmation enabled, actual delivery provider, and signup/recovery templates compatible with the existing POSTed email-code flow (template includes the provider token, not a fake local code). Verify expiry, resend/rate policy, duplicate-address behavior and interrupted registration recovery.
5. Actual refresh rotation/reuse policy and signed `session_id` semantics verified with the selected provider configuration.
6. Live logout/revocation and password-change behavior tested against both previously issued access JWTs and refresh credentials. Do not assume remote logout instantly invalidates a stateless JWT.
7. A separately approved SMS provider/configuration if phone OTP is required. This implementation does **not** claim phone-number verification or SMS delivery; technician contact phone remains self-reported.
8. Reviewed production consent/policy content and associated business/legal acceptance requirements. This phase did not fabricate legal documents or invent a consent-retention policy.

No credentials should be pasted into chat, committed or introduced as a workaround. Production Neon/Supabase data must not be used to satisfy these tests.

## 6. Database and migration results

One necessary reversible migration was added:

**`0019_auth_sessions_language`**, following existing `0018_operations_boolean_default`.

It adds:

- `auth_session_revocations(session_key PRIMARY KEY, revoked_at)`.
- Nullable `technician_profiles.preferred_language` with database check limiting non-null values to `en`, `hi`, `mr`.

No duplicate identity table, role system or technician profile was introduced. Existing user/account rows and identity constraints are retained. NULL preserves existing unselected preferences instead of inventing them.

- Readiness now expects the actual current schema head, so a server missing the revocation table does not advertise readiness.
- Updated explicit migration-test expected table/head inventories to include the actual new schema; no constraint, downgrade, restore or authorization assertions were removed.
- Complete SQLite migration upgrade/check/downgrade suite passed.
- Complete guarded PostgreSQL migrations/model consistency/constraints/concurrency and actual dump/restore tests passed at head 0019.
- New migration was applied only to disposable local Unix-socket `fixnear_test_phase6*` databases. No production schema or existing hosted account record was touched.

**Operational caveat:** Do not purge signed-session revocation rows while the corresponding provider session could still refresh. This phase intentionally adds no speculative retention job. A production rollback dropping the revocation table would remove replay protection and must not be performed without an authorized session-draining/revocation plan. Local reversible-migration testing is not approval for that production operation.

## 7. Executed security and authentication tests

| Requirement | Local evidence and boundary |
|---|---|
| Valid/duplicate customer registration | Existing provider-contract Node tests and backend idempotent provisioning tests pass; live provider unverified |
| Invalid registration | Existing bounded body/unknown field/name/password/consent validation plus new mandatory-language tests pass |
| Valid/invalid/unverified login | Existing provider-fixture auth tests pass; real unconfigured-provider browser returns 503, not success |
| Email verification | Existing fixed signup/customer/technician verification contracts, invalid/expired-code and provisioning retry tests pass; real delivery unverified |
| Resend/rate limits | Existing shared backend gate, CSRF/origin and new upstream 429 handling tests pass; real provider policy unverified |
| Technician registration | Existing real catalog/application transaction and pending-review tests pass, now requiring/persisting language |
| Self-approval/admin escalation | Backend rejects forbidden fields; operational approval guard and audited admin role rules remain tested |
| Customer/admin/mixed roles | Existing complete authorization suite retained; explicit mixed technician access preserved |
| Invalid/expired JWT | Existing real generated-key verifier tests and real BFF/browser integration pass |
| Revoked JWT/session | New generated-key tests prove exact-bearer denial and rotated-token denial for the same signed session reference |
| New session after logout | A distinct signed session reference remains usable; one account's logout does not revoke another account |
| Duplicate logout | Idempotent row count remains one; hashed reference only |
| Post-logout provisioning | Revoked credential cannot regain access through self-service provisioning |
| Revocation-store failure | Does not return successful revocation; no token leaked |
| Customer and technician browser logout | Actual HTTPS browser → Next BFF → FastAPI → disposable PostgreSQL; cookies cleared, reinstalled captured JWT still denied |
| Provider logout failure | Returned honestly as incomplete, including when durable local revocation succeeded |
| Password recovery/update | Existing provider-contract tests pass; new cleanup-failure feedback test passes; live recovery unverified |
| CSRF/origin/unsafe returns | Existing auth/BFF suites pass unchanged in their security assertions |
| Duplicate provisioning/linking | Existing database constraints, idempotency/concurrency and issuer+subject mapping tests pass; no unverified-email linking |
| Cross-account access | Existing customer/technician/booking isolation tests remain in full regression |

### What is real versus fixture-based

- **Real local application integration:** Browser → Next production server/BFF → FastAPI → migrated disposable PostgreSQL, with genuine RSA JWT signature/issuer/audience/expiry verification. Signed test `session_id` values are included for new logout tests.
- The opt-in `backend/tests/support/phase6_server.py` replaces only remote signing-key retrieval with an ephemeral local test resolver and creates synthetic isolated test records. It rejects non-test environments, remote hosts, non-disposable database names and unsafe socket locations. Production entry points do not import it.
- Customer/technician logout browser tests run through a temporary local HTTPS reverse proxy, using an explicitly self-signed-test-certificate-tolerant browser context. Production TLS/BFF validation is not disabled. The proxy overwrites Host/forwarded origin headers rather than forwarding browser claims. Real Origin/CSRF checks remain enabled.
- For these logout tests **auth session, logout, BFF domain calls and database effects are not intercepted**. With no provider configured, `/api/auth/session` correctly returns a CSRF-bearing unavailable response; the logout UI still attempts actual backend revocation and reports external incompleteness.
- Unconfigured-provider login/recovery browser tests use valid local HTTPS/Origin/CSRF and assert **503** (not an origin-rejection false positive).
- **Provider-contract fixtures only:** Node tests stub provider HTTP responses to cover credential exchange, duplicate behavior, OTP/recovery, refresh, cleanup and failures. An explicitly isolated browser signup-form test stubs signup/session solely to assert nonsecret draft/language behavior. These are not live Supabase tests and are not evidence that any email/SMS was sent.
- Existing Phase 5 management mutation tests retain their documented isolated CSRF-session fixture while domain reads/writes go to the actual local backend/database.
- Private signing keys/tokens stay in `/tmp`, token files mode 0600. No credentials are in persisted evidence, frontend localStorage/sessionStorage or public component props.

## 8. Full final verification results

| Check | Final result |
|---|---|
| Full backend pytest | **447 passed, 0 failed, 0 skipped**, 70.14 seconds |
| Full frontend API/auth Node suite | **91 passed, 0 failed, 0 skipped**, 1.804 seconds |
| Complete browser regression | **326 passed, 0 failed, 0 skipped**, 5.5 minutes |
| ESLint | PASS |
| Strict TypeScript (`tsc --noEmit`) | PASS |
| Production Next build | PASS |
| Ruff | PASS |
| Python compileall | PASS |
| pip dependency check | PASS — no broken requirements |
| Alembic heads | PASS — single head `0019_auth_sessions_language` |
| Migration upgrade/downgrade/model check | PASS in full backend suite |
| PostgreSQL dump/restore and application checks | PASS in full backend suite |
| Git whitespace | PASS |

Backend tests increased from 433 to 447; frontend API/auth tests from 84 to 91; browser tests from 314 to 326. Earlier Phase 1–5 regressions remain included. Legacy demo regression tests passing do not certify those demos as real products.

One existing Starlette/httpx TestClient deprecation warning remains. No dependency was upgraded or warning hidden. No configured mypy/pyright project check exists; no separate Python static-type-check pass is claimed. New contracts use Python annotations/Pydantic and configured lint/compile/runtime checks.

### Exact final commands

From repository root:

```sh
ROOT=$(cat /tmp/fixnear-phase1-pg-root)
FIXNEAR_TEST_PG_BIN="$PWD/.venv/lib/python3.11/site-packages/pgserver/pginstall/bin" \
FIXNEAR_TEST_POSTGRES_URL="postgresql+psycopg:///fixnear_test_phase6?host=$ROOT/socket&port=55432" \
  .venv/bin/python -m pytest -q backend/tests
.venv/bin/ruff check backend
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pip check
.venv/bin/python -m alembic -c backend/alembic.ini heads
git diff --check
```

From `frontend/`:

```sh
npm run lint
npm run typecheck
npm run test:api
FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000 \
NEXT_TELEMETRY_DISABLED=1 npm run build
LD_LIBRARY_PATH=/tmp/al2023/lib \
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/tmp/chromium \
PLAYWRIGHT_CHROMIUM_ARGS='--no-sandbox --disable-dev-shm-usage --use-gl=angle --use-angle=swiftshader' \
FIXNEAR_E2E_REAL_CATALOG=1 FIXNEAR_E2E_REAL_DASHBOARD=1 \
FIXNEAR_PHASE4_TOKEN_FILE=/tmp/fixnear-phase6/tokens.json \
FIXNEAR_PHASE5_TOKEN_FILE=/tmp/fixnear-phase6/tokens.json \
FIXNEAR_E2E_REAL_TECHNICIAN=1 FIXNEAR_E2E_REAL_AUTH=1 \
FIXNEAR_PHASE6_TOKEN_FILE=/tmp/fixnear-phase6/tokens.json \
  npm run test:e2e -- --workers=2
```

Disposable API setup: existing Alembic chain upgraded to head on `fixnear_test_phase6_verified`, `APP_ENV=test FIXNEAR_PHASE6_ISOLATED=1`, Uvicorn `tests.support.phase6_server:app` on local TLS 8444. Next production uses local CA trust, `FIXNEAR_API_BASE_URL=https://localhost:8444`, `FRONTEND_URL=https://localhost:3443` and exact runtime host allowlists. The temporary HTTPS proxy on 3443 overwrites forwarded Host/protocol; `FIXNEAR_TRUST_PROXY_HEADERS=true` is confined to this owned local proxy setup. Browser JWT fixtures remain ephemeral. These are test settings, not deployment instructions or live secrets.

### Failures resolved, not concealed

- First backend full run: 441 passed, four failures exposed the expected-table inventory and readiness/head assumptions still pointing to the old schema. Updated the real readiness head and explicit migration inventories for 0019, preserving the substantive migration/restore assertions. Subsequent complete suites passed.
- First new browser subset: 10 passed, two locator failures. A wrapped select label included option text, so the test now uses its combobox role/name prefix; the error locator now excludes Next's empty route-announcer alert. Both targeted reruns passed without changing error/security behavior.
- The disconnected-provider browser case was strengthened to use real HTTPS and assert 503, avoiding treating a bad-Origin 403 as provider verification.
- Initial full browser run passed 326/326. After visual inspection separated adjacent login links and improved touch targets, rebuilt and reran the **entire latest suite**, again 326/326. Latest screenshots match that final build.

## 9. Responsive, accessibility and screenshot evidence

Six real auth pages captured at each of **320, 360, 390, 430, 768, 1024 and 1440px**, for **42 screenshots**:

- `docs/phase6-evidence/auth-login-{width}.png`
- `docs/phase6-evidence/auth-signup-{width}.png`
- `docs/phase6-evidence/auth-signup-technician-{width}.png`
- `docs/phase6-evidence/auth-verify-email-{width}.png`
- `docs/phase6-evidence/auth-forgot-password-{width}.png`
- `docs/phase6-evidence/auth-reset-password-{width}.png`

At every width/page, checked horizontal overflow, runtime errors and automated axe WCAG A/AA rules with reduced-motion preference. Mobile technician registration and desktop login were visually inspected. Visible service choices are actual local catalog records from the isolated test database; no production fixture/fallback was added.

Labels, native validation, clear pending/disabled states, password visibility controls, keyboard access and readable form fields reuse the existing auth visual system. No decorative social-login/phone-login control was added without a real integration.

**Physical Android hardware, TalkBack, actual SMS delivery, low-bandwidth field conditions and cross-vendor browser certification: NOT TESTED.** Automated desktop Chromium viewport/axe tests are not equivalent.

Durable logs: `backend-tests.txt`, `frontend-api-tests.txt`, `browser-tests.txt`, `production-build.txt`, `frontend-checks.txt`, `python-checks.txt`; machine-readable `results.json` and `working-tree-audit.json`, all in `docs/phase6-evidence/`.

## 10. Files created, modified and deleted

Relative to the Phase 6 initial working tree, not the older HEAD:

### New source/test/migration files (5)

1. `backend/migrations/versions/0019_auth_sessions_language.py` — necessary durable revocation/language migration.
2. `backend/tests/test_auth_session_lifecycle.py` — generated-key logout/replay/rotation/isolation/failure/anonymous-session tests.
3. `backend/tests/support/phase6_server.py` — explicitly guarded disposable real integration harness.
4. `frontend/features/auth/components/LogoutButton.tsx` — actual sign-out action and honest cleanup feedback.
5. `frontend/e2e/phase6-auth.spec.ts` — 12 additional browser cases, including 42 captures and real HTTPS customer/technician logout.

Also added this report and `docs/phase6-evidence/` artifacts.

### Existing source/test files modified (26)

Backend:

- `backend/app/api/v1/accounts.py` — persist required application language; idempotent signed-session logout endpoint.
- `backend/app/api/v1/health.py` — expect actual 0019 schema readiness.
- `backend/app/auth/authorization.py` — durable revocation guard for protected accounts.
- `backend/app/auth/tokens.py` — validated internal session hash, signed-session ID validation and anonymous-identity rejection.
- `backend/app/models/__init__.py` — register/export revocation model.
- `backend/app/models/user_management.py` — revocation model and constrained nullable language.
- `backend/app/schemas/accounts.py` — complete technician application requires language.
- `backend/app/schemas/technician_management.py` — private preference retrieval/update contract.
- `backend/app/services/account_provisioning.py` — revoked identities cannot reprovision.
- `backend/app/services/technician_management.py` — private preference read/write, without resetting review solely for language.
- `backend/tests/test_database_migrations.py` — expected new table, same upgrade/downgrade/drift assertions.
- `backend/tests/test_postgresql_migrations.py` — actual head 0019.
- `backend/tests/test_production_readiness.py` — actual head 0019.
- `backend/tests/test_technician_registration.py` — valid language in existing application fixture and explicit missing/invalid/preference/no-self-approval tests.

Frontend:

- `frontend/app/login/page.tsx` — duplicate guard, honest logout feedback and usable setup/recovery links.
- `frontend/features/auth/components/RecoveryForm.tsx` — duplicate guard and cleanup warning.
- `frontend/features/auth/components/SignupForm.tsx` — mandatory language/draft, honest catalog error and touch targets.
- `frontend/features/auth/components/VerifyEmailForm.tsx` — duplicate guards/draft cleanup/touch targets.
- `frontend/features/auth/components/LogoutButton.tsx` is new, listed above.
- `frontend/features/dashboard/components/DashboardShell.tsx` — actual customer desktop/mobile sign-out entry.
- `frontend/features/technician/components/TechnicianProWorkspace.tsx` — actual Pro desktop/mobile sign-out entry.
- `frontend/features/technician/components/TechnicianApiManagementPage.tsx` — existing authorized form can display/save language.
- `frontend/lib/api/technician-management.ts` — typed private language fields.
- `frontend/lib/server/auth.ts` — local-first/honest logout, upstream throttles and recovery cleanup result.
- `frontend/tests/auth-api.test.mjs` — confirm backend-before-provider revoke and honest failure/cookie behavior.
- `frontend/tests/recovery-api.test.mjs` — cleanup failure must not be concealed.
- `frontend/tests/signup-api.test.mjs` — provider throttles not presented as successful delivery.

### Regenerated prior evidence (2)

The complete preserved Phase 5 browser tests automatically refresh their screenshots. The two desktop captures `docs/phase5-evidence/technician-1024.png` and `technician-1440.png` now include the legitimate added sign-out action; they differ from the Phase 6 initial hashes. The other initial files not listed above remain byte-identical. This evidence regeneration is disclosed, not represented as unchanged historical images. No prior report or prior source functionality was removed.

**Deleted files: none.** All **540 initial files remain present**; 26 source/test files plus the two generated captures changed. No dependency manifests/lockfiles, old migration revisions, homepage/catalog implementation, prior reports or unrelated business areas were edited in Phase 6.

## 11. Security limits and remaining blockers

1. **Live provider acceptance is blocked.** Connected-project discovery returned no projects; no permitted runtime credentials or delivery configuration exist. None of the successful fixture tests establish live signup, credentials, verification, recovery, refresh or remote revocation behavior.
2. **Signed-session semantics must be verified live.** Local tests prove the implemented rule for a genuine signed UUID `session_id`. If a selected provider does not preserve that ID across refresh, its session integration needs explicit adaptation and verification. No provider-side rotation/revocation guarantee is asserted here.
3. **Legacy tokens without session IDs:** exact bearer replay is blocked after local logout, but a different refreshed legacy token is not guaranteed blocked if provider revocation fails. The UI reports incomplete external revocation. This is not advertised as full legacy-session revocation.
4. **Password reset is not global JWT invalidation.** The real provider update/cleanup adapter and honest failure reporting exist, but this phase does not claim all historical access tokens for all sessions become unusable immediately after a password change. Live provider behavior and an approved all-session invalidation policy remain required. Account suspension still independently denies protected app access.
5. **Failed/expired-token logout:** cookies are cleared with explicit incomplete feedback when the backend/provider cannot verify revocation. Clearing cookies does not prove a captured credential was invalidated. Already in-flight authorized requests are not retroactively cancelled.
6. **Revocation persistence/retention:** preserve rows while corresponding sessions may refresh. No unverified pruning/rotation job, token registry or speculative production maintenance subsystem was introduced.
7. **No verified phone/SMS flow.** A technician-entered phone number remains unverified. No fake OTP, contact badge or sent-SMS status exists.
8. **Contact/consent details:** app identity is not linked by email alone; existing provider-confirmation assumptions must be validated with confirmation enabled. Existing consent checkbox validation is not a newly certified legal consent-retention system; approved legal content/policy remains an external business requirement.
9. **Interrupted onboarding storage:** existing tab-scoped drafts contain user-entered name/email/professional/contact data, not secrets. They are treated as untrusted input and revalidated by backend. They are not an encrypted server-side draft system or automatic verified contact source.
10. **Rate-limit boundary:** existing shared BFF-peer gate and provider-contract behavior pass tests. Production ingress/distributed deployment and provider quotas were not exercised. No claim of complete abuse prevention or unlimited-capacity availability.
11. **Hardware/production:** physical Android and live delivery/provider/network behavior remain unverified. No deployment, hosted CI run or production-readiness claim.

These limits are why the single final status is **PARTIALLY COMPLETED**, despite all final local tests passing.

## 12. Final preservation and phase boundary

Branch and HEAD unchanged. All initial files remain. Prior Phases 1–5 functionality passes the complete relevant local regressions. No commit, push, merge, deployment, live credentials, production Neon/Supabase operation, unrelated cleanup, dependency upgrade or Phase 7 work occurred.
