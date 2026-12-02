# Supabase Auth setup and live acceptance guide

**Scope:** finish Phase 6 identity integration using the existing FixNear architecture. This document is not deployment authorization or a claim of live verification.

**Current discovery (2026-11-30 UTC):** Supabase connector is enabled but returned no accessible projects. No actual provider URL/key, issuer/JWKS configuration or authorized test mailbox is available in this workspace. No project or credential was created. Follow this guide in an owner-controlled, isolated nonproduction environment first. Do not use production customer/technician records.

## 1. Safety and ownership prerequisites

1. The owner must select an existing approved nonproduction Supabase project and confirm the correct organization/account can access it. If no project exists, obtain explicit owner authorization before creating one. An empty connector list can also mean the connection lacks access; reconnect with the correct organization rather than inventing a project reference.
2. Confirm who owns the frontend host, private API service, disposable application PostgreSQL database, Redis and authorized test mailbox. There is no selected hosting-provider deployment or live domain in this repository session. Use actual owner-configured origins, not example domains from docs/tests.
3. Use dedicated customer/technician test identities with explicit permission to receive test mail. Do not access arbitrary mailboxes or send messages to real customers to prove delivery.
4. Copy secrets directly from the appropriate provider dashboard into the appropriate hosting **server environment/secret manager**. Never paste them into chat, terminal command arguments/history, issues, screenshots, reports or Git. Disable shell tracing and request/body/cookie logging. Do not export HAR files containing credentials.
5. No Supabase service-role/secret key is required by this auth integration. `SUPABASE_ANON_KEY` must be the project's public/publishable-compatible or legacy **anon** key, not a service-role key. Do not invent a service-role environment variable. Any future separately authorized service-role integration belongs exclusively in a privileged backend secret manager, never Next public variables/browser code.
6. Do not change production email templates, signing keys, redirect policy or existing user records to run these tests. Use the approved isolated project first.

## 2. Confirm the actual project and signing configuration

In the selected project's Supabase Dashboard, open its project/API settings (menu labels can vary) and Authentication settings:

- Record the project URL privately; the configured `SUPABASE_URL` must be its HTTPS **origin**, without credentials, query, fragment or `/auth/v1` suffix. Both Next.js and FastAPI must refer to the same project.
- The expected backend issuer is exactly the selected project origin followed by **`/auth/v1`**, with no trailing slash. Set this as `SUPABASE_JWT_ISSUER` after confirming it against an actual issued JWT privately.
- The expected JWKS URL is that issuer followed by **`/.well-known/jwks.json`**. Set `SUPABASE_JWKS_URL` accordingly. Confirm the endpoint exposes the project's actual public signing keys and the JWT `kid` resolves to the expected public key.
- FixNear's verifier supports **ES256 and RS256 only**. A project still issuing legacy HS256/shared-secret tokens is incompatible with this verifier. Arrange a reviewed asymmetric signing-key configuration/migration in the isolated project; do not weaken the verifier to accept an algorithm because a live test failed. Do not rotate production signing keys as an experiment.
- `SUPABASE_JWT_AUDIENCE` defaults to **`authenticated`**. Confirm the actual signed audience; do not trust the unverified decoded JWT or a browser-supplied value as proof.
- Confirm actual access-token expiry, not-before/issued-at behavior and clock synchronization. Preserve configured verification leeway rather than treating a token as expired the instant its timestamp passes if the verifier still permits its configured skew.
- Confirm normal signed user tokens contain a UUID **`session_id`**, and that refreshing within the same provider session preserves that ID. FixNear hashes this signed reference with issuer and subject for durable logout denial.
- Disable anonymous sign-in for this product flow. FixNear rejects signed `is_anonymous: true` identities. Disable unused social/magic-link/phone providers rather than advertising unsupported entry points.

A decoded token is not evidence of a valid signature, current session or application permission. Use the existing FastAPI verifier and protected routes for acceptance.

## 3. Configure email/password, confirmation and real delivery

In **Authentication → Providers / Sign-in methods → Email** (or the equivalent dashboard screen):

1. Enable email/password authentication and public signup for the approved test project.
2. **Require email confirmation.** Do not enable auto-confirm to make the test pass. Registration is not verification, and technician verification remains a separate application-admin process.
3. Align password policy with the UI/BFF: registration/reset accepts passwords of **12–128 characters**, matching confirmation. Stronger provider rules may be used, but must be surfaced and tested; do not silently lower provider policy.
4. Configure an actual authorized SMTP/email delivery service through the provider's dashboard. Enter SMTP credentials **there**, not in the app repository. Verify sender/domain ownership and the intended authorized recipient allowlist or provider sandbox restrictions. A provider accepting an HTTP request does not prove an email arrived.
5. In **Authentication → Email Templates**, configure both signup confirmation and password recovery messages to display Supabase's **`{{ .Token }}`** as an email code. The BFF accepts **6–8 decimal digits**, submitted in a POST body. If the selected provider configuration issues a different format, stop and reconcile the contract explicitly.
6. Tell the recipient to open the corresponding application page and enter the code. Do **not** rely solely on `{{ .ConfirmationURL }}` or URL access-token fragments: this repository does not implement a magic-link/PKCE/code-exchange callback.
7. Review and record actual code expiry and resend/rate limits in the provider dashboard. Test expiry by waiting beyond that configured lifetime or by another documented provider-supported isolated method. Do not hardcode or expose test codes, disable expiry or pretend an invalid code was verified.
8. Prove actual delivery by observing the message in the **authorized test mailbox**. Keep only a redacted timestamp/outcome in acceptance evidence; exclude codes, recovery links and personal content.

The application has no SMS/phone OTP flow or provider credential variables for it. Technician phone is self-reported, **not verified**. Do not enable SMS auto-confirm or label phone verification complete. A later authorized phone integration requires its own actual provider configuration and tests.

## 4. Site URL and redirect allowlist

In **Authentication → URL Configuration**:

- Set **Site URL** to the actual trusted frontend HTTPS origin used in `FRONTEND_URL` for that environment.
- If the provider requires additional landing URLs, allow only the actual frontend's **`/verify-email`** and **`/reset-password`** pages, using exact approved origins/paths. Their presence is not an implemented callback. No wildcard production/preview domains and no invented `/auth/callback` route.
- For an approved local development environment only, separately allow its exact loopback origin/landing pages as required. Do not add broad localhost/preview patterns to production.
- The supported flow is **email code → user opens app → POST code**, not a provider-token URL landing flow. Code templates must remain compatible with that choice.
- The BFF does not pass arbitrary browser `redirect_to` values to the provider. Login `next` destinations use the existing narrow customer/technician allowlists; external/protocol-relative/traversal destinations must be rejected. Admin routing retains precedence.

Test an actual email from each template. A message that contains only a confirmation/recovery link will not become functional merely by adding a redirect allowlist entry.

## 5. Refresh rotation and session policy

In the project's Auth/session/security configuration:

1. Enable provider-supported refresh-token rotation; record the actual reuse interval and expiry/inactivity/max-session policies. Use reviewed provider-supported values, not invented defaults in this guide.
2. Confirm the application's session lifetime expectations: existing access-cookie lifetime is capped at **one hour** or the provider's shorter `expires_in`; refresh-cookie lifetime is **30 days**, subject to the provider's actual acceptance policy. A cookie's existence does not mean the provider still accepts it.
3. Verify `/api/auth/session` validates an access credential with the provider; if necessary it exchanges the HttpOnly refresh credential and writes the **returned rotated refresh credential** back to HttpOnly cookies.
4. Measure supported reuse behavior under the provider policy. A permitted grace/reuse window is not the same as permanent token reuse. Concurrency and interrupted-refresh behavior require live testing; the local contract suite alone does not certify them.
5. Verify the signed `session_id` stays stable for a refreshed session and changes for a genuinely new sign-in/session, as expected by the local revocation implementation.
6. Test both local application denial and provider session termination after logout. Provider refresh revocation does not automatically prove already-issued stateless access JWTs are invalid.

Do not purge `auth_session_revocations` while the corresponding provider session could still refresh. No automatic pruning is implemented. Do not drop the table or downgrade migration 0019 without a separately authorized session-draining/rollback plan.

## 6. Exact environment variables and placement

These names are taken from `.env.example`, `frontend/.env.example`, `backend/app/core/config.py`, `backend/app/core/production.py`, `frontend/lib/server/auth.ts`, `frontend/host-policy.mjs` and `frontend/production-config.mjs`. Do not add `NEXT_PUBLIC_` versions of auth/database variables.

### Next.js server / BFF environment

For local development use the ignored **`frontend/.env.local`**. For hosted verification use the **Next.js service's** environment/secret settings. FastAPI's root `.env` does not automatically configure Next.

| Exact variable | Required value/purpose |
|---|---|
| `NODE_ENV` | `production` for production build/start/production shape gate; framework sets development mode for `npm run dev`. Do not weaken cookie behavior to test production. |
| `FRONTEND_URL` | Exact trusted browser origin. HTTPS in production; no path/query/fragment. Must match actual auth mutation Origin. |
| `FIXNEAR_API_BASE_URL` | Server-only FastAPI origin. HTTPS in production. Existing code permits `BACKEND_URL` as a fallback, but configure one unambiguous canonical target. |
| `FIXNEAR_ALLOWED_HOSTS` | Comma-separated exact frontend authorities; nondefault ports must be included. Required for production Next startup/build. No scheme/path/wildcard. |
| `FIXNEAR_TRUST_PROXY_HEADERS` | `false` by default. `true` only behind a controlled private ingress which overwrites single forwarded Host/protocol values and prevents direct access to Next. Next cannot authenticate proxy peers itself. |
| `SUPABASE_URL` | Selected project's HTTPS origin, same project as FastAPI issuer/JWKS. |
| `SUPABASE_ANON_KEY` | Selected project's public/publishable-compatible or legacy **anon** API key. Store server-side; never service-role/secret credentials. |

### FastAPI environment

For local development the actual settings loader reads the ignored **repository-root `.env`**. For hosted verification use the **API service's** environment/secret manager. Do not assume a file in `backend/.env` is automatically loaded.

| Exact variable | Required value/purpose |
|---|---|
| `APP_ENV` | `production` for production validation; `development` for explicit local provider development; `test` only for isolated automated tests. Do not label a live deployment `test` to bypass checks. |
| `SUPABASE_URL` | Selected project's HTTPS origin. FastAPI does not infer issuer/JWKS automatically from it. |
| `SUPABASE_JWT_ISSUER` | Exact selected origin + `/auth/v1`. |
| `SUPABASE_JWKS_URL` | Exact issuer + `/.well-known/jwks.json`. |
| `SUPABASE_JWT_AUDIENCE` | Actual expected audience; existing default `authenticated`. |
| `SUPABASE_JWT_LEEWAY_SECONDS` | Existing default 30; supported range 0–120. Record policy/clock behavior rather than weakening verification. |
| `SUPABASE_JWKS_CACHE_TTL_SECONDS` | Existing default 300; supported range 30–3600. Live key rotation still needs verification. |
| `DATABASE_URL` | Existing application PostgreSQL/Neon database URL, not the Supabase Auth database or a browser value. Use only an authorized disposable/nonproduction target for verification. Production gate requires `postgresql+psycopg`, authenticated credentials and `sslmode=verify-full`. |
| `ALEMBIC_DATABASE_URL` | Optional separate migration connection. If set, it must target the intended approved schema and satisfy production validation too. Keep migration credentials separate/restricted. |
| `FRONTEND_URL` | Actual frontend HTTPS origin in production; consistent with Next setting. |
| `BACKEND_URL` | Actual API HTTPS origin in production. |
| `BACKEND_ALLOWED_HOSTS` | JSON array of exact API DNS hostnames, no ports; include hostname from `BACKEND_URL`. This differs from Next authority syntax. |
| `CORS_ORIGINS` | JSON array, only approved exact frontend origin(s). Supported browser requests go same-origin through BFF; do not enable wildcard credentialed CORS. |
| `RATE_LIMIT_ENABLED` | Must remain `true` in production. |
| `RATE_LIMIT_REDIS_URL` | Production requires authenticated TLS Redis (`rediss`); connection failure must fail closed. This is an API secret, not a Next/browser value. |
| `RATE_LIMIT_TRUSTED_PROXIES` | JSON array of only actual approved private ingress addresses/narrow CIDRs; default empty. Run Uvicorn with `--no-proxy-headers` so the app sees the actual network peer. |
| `RATE_LIMIT_AUTH_LIMIT`, `RATE_LIMIT_AUTH_WINDOW_SECONDS` | Existing defaults 20 attempts / 60 seconds. Shared BFF-peer ceiling, not a complete per-user abuse limit. Configure provider and trusted-edge limits separately. |
| `LOG_LEVEL` | Use permitted production `INFO`, `WARNING`, `ERROR` or `CRITICAL`; never enable credential/body logging. |

Other existing production prerequisites remain enforced: PostgreSQL pool bounds (`DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`, `DATABASE_POOL_TIMEOUT_SECONDS`), enabled distributed limiting, and disabled unverified media adapters (`STORAGE_PROVIDER=disabled`, `STORAGE_SCANNER_MODE=disabled`). Keep `MOCK_WEBHOOK_TEST_SECRET` unset in production. This guide does not authorize other roadmap features.

`SUPABASE_ANON_KEY` is present in the shared root example for the BFF but is **not consumed by FastAPI's JWKS verification**. FastAPI does not need a service-role key or the provider signing private key.

### Safe entry into dashboards

- **Supabase Dashboard:** configure Auth settings, signing configuration, templates and SMTP credentials in the isolated project's own settings. Copy only the needed project URL/public-project key to the relevant app service environment settings.
- **Application hosting provider:** select the actual authorized project/service → its Environment Variables / Secrets panel. Set Next-only values on Next; set database/Redis/JWKS values on FastAPI; set common origins consistently. Names of hosting UI panels differ; no host has been chosen/configured by this session. If using separate preview/staging/production scopes, explicitly select the isolated scope and do not propagate test settings to production.
- Use the hosting secret manager's protected/encrypted value inputs for database/Redis credentials and any future privileged backend secret. Do not place secrets in build arguments, client-exposed variables, checked-in YAML or Docker layers. No hosting deployment is authorized here.
- **Local files:** copy examples only if absent, restrict file permissions, edit privately and verify Git ignores the files. Never overwrite an existing owner's env file.

```sh
# Repository root; never print actual file contents.
test -e .env || cp .env.example .env
test -e frontend/.env.local || cp frontend/.env.example frontend/.env.local
chmod 600 .env frontend/.env.local
git check-ignore .env frontend/.env.local
# This must list only intended examples, not credential-bearing env files:
git ls-files -- '.env*' '**/.env*'
```

Do not blindly `source` dotenv files into a shell: JSON arrays and other dotenv syntax are not necessarily shell-safe. The backend and Next load their documented files; standalone validation commands require a deliberately loaded environment.

## 7. Configuration and startup checks — without disclosing values

From repository root, with the approved backend environment already loaded securely:

```sh
# Offline shape validation; field codes only, no provider requests/secret output.
APP_ENV=production PYTHONPATH=backend .venv/bin/python -m app.core.production
.venv/bin/python -m alembic -c backend/alembic.ini heads
```

From `frontend/`, with the approved **production-shaped HTTPS** service environment already loaded:

```sh
NODE_ENV=production npm run validate:production
```

The standalone Node validator does not automatically load Next's `.env.local`. For an owner-controlled local production-shaped validation environment on the repository's Node version, load the file explicitly without printing it:

```sh
NODE_ENV=production node --env-file=.env.local production-config.mjs
```

This will intentionally fail if the file still contains development HTTP origins or missing credentials. Do not weaken the production checks to make local HTTP values pass. A successful shape check validates names/formats, **not connectivity or identity behavior**.

- FastAPI production construction runs its production validator; missing/unsafe issuer/JWKS/project/database/Redis settings fail startup with fixed field codes. Redis startup also verifies its configured store. `/api/v1/ready` checks database schema head **`0019_auth_sessions_language`** and limiter operation, not live auth/email delivery.
- Next startup/build enforces the exact host allowlist. The public frontend can otherwise build with provider configuration absent; auth operations then return unavailable, not fake sessions. For an approved production runtime, make `npm run validate:production` a required pre-start/release step in the owner-controlled hosting configuration. The repository does not wire this into `npm run build`, so it does not require production secrets for public-page CI builds.
- No verified container/hosting manifest was found for this session; do not assume an old preparation runbook constitutes deployment or configures secrets. The older production runbook mentions head 0018; **current application readiness is 0019**.

Do not apply migrations to production as part of this guide. Upgrade/check/restore rehearsal belongs on an approved disposable target with explicit owner approval. Do not stamp a version or use `metadata.create_all()` to bypass migrations.

## 8. Local verification commands and honest boundaries

These commands do **not** verify live email/provider behavior:

```sh
# Repository root; configured Python development environment required.
.venv/bin/ruff check backend
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q backend/tests/test_access_token_verification.py \
  backend/tests/test_auth_session_lifecycle.py \
  backend/tests/test_account_authorization.py \
  backend/tests/test_technician_registration.py

# From frontend/
npm run test:api
npm run lint
npm run typecheck
FIXNEAR_ALLOWED_HOSTS=localhost:3000,127.0.0.1:3000 npm run build
```

Full backend tests with backup/restore require **only a fresh guarded disposable Unix-socket PostgreSQL cluster**, never a hosted production URL:

```sh
# Set these through the isolated local test environment, not to a real application DB:
# FIXNEAR_TEST_POSTGRES_URL: postgresql+psycopg URL, database fixnear_test_*,
# local /tmp/ Unix socket, no remote host/overridden connection options.
# FIXNEAR_TEST_PG_BIN: approved local pg_dump/pg_restore binary directory.
.venv/bin/python -m pytest -q backend/tests
```

Without those opt-ins the existing PostgreSQL subset can skip; that is not complete PostgreSQL verification. The full local browser command and guarded offline-JWT/TLS harness are recorded in `PHASE6_FINAL_VERIFICATION.md`. Do not point `tests.support.phase6_server` at a live provider application database. Its generated keys/accounts are isolated automated fixtures, **not a development auth shortcut or production login path**.

## 9. Live integration acceptance — owner-operated, dedicated test accounts

Run only after configuration, test mailbox access and a safe environment are approved. Do not use the offline-JWT harness or intercepted provider responses for this section. Do not claim a live test ran merely because the local suites passed.

For each case record only environment/artifact identifier, UTC time, expected/actual result and redacted correlation IDs. Never capture passwords, OTPs, JWTs, refresh cookies, raw provider session IDs or private mailbox contents in evidence.

1. **Customer registration:** use `/signup`; confirm necessary input validation/consent, provider confirmation requirement and no auth tokens in browser local/session storage. Observe actual email arrival in the authorized mailbox. Repeating signup must not disclose account existence or create duplicate application rows.
2. **Customer verification:** enter the actual emailed code at `/verify-email` as Customer. Verify provider confirmation, then genuine backend provisioning and customer dashboard access. Repeat interrupted setup safely. Confirm one application user per issuer+subject, one customer profile/grant and no admin/technician grant from the customer route.
3. **Negative verification:** reject an invalid code and a genuinely expired provider code, with no profile/verified-contact success. Test resend within the real configured rate restriction and after it. Evidence must distinguish a conditional anti-enumeration response from actual delivery.
4. **Login/account status:** valid confirmed customer login succeeds; wrong credentials, unconfirmed identity, suspended/disabled/pending application account and unavailable provider cannot obtain protected access. Confirm safe retained booking/dashboard return and rejection of external/traversal returns.
5. **Technician registration:** use `/signup/technician`, explicitly choose English/Hindi/Marathi, actual catalog skill(s), professional/contact and coverage information. Verify the mailbox code and genuine application transaction. Missing/unsupported language, inactive service, bad phone/PIN and arbitrary role/status fields must fail backend validation. Registration must be `pending_review`, not approved; operational bookings remain denied.
6. **Provisioning/roles:** in the isolated DB, inspect only authorized test rows. Repeated callbacks/provision requests must preserve identity mapping/unique constraints and audit records. Public registration cannot grant admin. Explicit mixed technician grants follow existing policy; admin/customer-only grants do not inherit technician access. Existing mixed customer-home restriction is separate. Do not grant roles to production users for testing.
7. **Session/refresh:** use HTTPS and inspect cookie **attributes privately**, not secret values in reports. Verify Secure/HttpOnly/Strict, `/` path, no Domain and `__Host-` names in production. Allow access expiry under actual provider policy; call the existing session flow and verify successful rotation/new cookies and continued backend access. Test expired/invalid/reused refresh credentials according to the provider's grace window; failure must not manufacture a session. Never move refresh credentials into JavaScript storage.
8. **Logout/replay:** for customer and technician separately, capture a test credential only inside a private authorized test tool's memory; sign out normally. Confirm backend durable revocation and provider logout response, cleared cookies and public navigation. Attempt protected API use with the captured access credential, then with an actually rotated credential from the **same provider session**: both must be denied by FixNear. Verify persisted denial across API worker restart using the same test database. A different new login/session must work. Do not publish captured credentials.
9. **Provider-side revoke:** separately verify the real provider no longer accepts that session's refresh credential. A provider 2xx response alone does not prove all stateless access JWTs globally expired. Record remote and FixNear results separately. Do not report global revocation without measuring it.
10. **Recovery:** request instructions at `/forgot-password`, observe actual authorized mailbox arrival, enter actual recovery code and new password at `/reset-password`. Verify invalid/expired code denial, successful password change, normal login with the new password and failure with the old one. Confirm `recoverySessionRevoked` outcome and UI warning behavior on cleanup failure. Test other preexisting sessions separately; **immediate global historical-JWT invalidation is not implemented/certified** by this adapter.
11. **Failure/abuse:** in the isolated environment use approved fault injection/provider-supported controls for downtime, invalid key/issuer/audience, mail failure, rate limiting, network interruption and refresh/recovery failure. Never cut off or modify production infrastructure. Confirm generic non-enumerating feedback and no silent fake success. Do not weaken CSRF/Origin/JWT checks to complete a test.
12. **Cross-account/privacy:** test customer A/B and technician A/B records, signed JWT with wrong issuer/audience/algorithm, expiry/not-before, caller-supplied owner IDs, unapproved operations and public verification-document access. Backend denial is mandatory independent of navigation.

Some negative provider conditions may not be safely reproducible in a given hosted environment. Mark them **UNVERIFIED**, not passed through fixture substitution. A provider restriction or grace interval requires a documented expectation, not a changed assertion to conceal it.

## 10. Common errors and diagnosis

| Symptom | Check safely |
|---|---|
| Supabase connector shows no projects | Correct organization/account/project membership; reconnect if needed. Do not create a project or guess IDs without approval. |
| Auth returns 503 | Runtime Next credentials/URLs, actual backend gate reachability, provider/network availability and Redis. A successful public-page build is not auth configuration. |
| Backend protected API returns 401 | Signature/kid/algorithm, issuer/audience, expiry/not-before/leeway, signed session reference, anonymous flag and durable local revocation. Do not print the JWT. |
| Auth mutation returns 403 | Exact `FRONTEND_URL`, HTTPS browser Origin, valid CSRF cookie/header and controlled proxy Host/protocol settings. Do not disable checks. |
| API returns 403 with valid identity | Database account status/actual grants and operational technician approval. Identity-provider role metadata is not authorization. |
| Email not received | Actual SMTP sender/domain, authorized recipients/provider restrictions, delivery logs and spam folder in the approved mailbox. API acceptance is not delivery evidence. |
| Email contains only a login/reset link | Configure the correct `.Token` code templates. No link callback exists in this application. |
| Verification succeeded but profile setup failed | Existing idempotent retry at `/verify-email`; check approved DB/migrations/provision endpoint. Do not create duplicate accounts or merge by unverified email. |
| Technician application remains incomplete | Explicit supported language, actual active catalog choices, validated fields and missing requirements. Never manually mark it approved to bypass tests. |
| Logout displays incomplete | Inspect redacted local/provider outcomes. Browser cookie removal is not proof of provider revocation; legacy no-session-ID tokens have exact-token-only local revocation. |
| Password changed but cleanup warning appears | Update happened, but provider recovery-session cleanup was not confirmed. Do not retry an already-consumed code as proof of success or claim global logout. |
| Production shape gate fails | Correct the named field in the secure settings. It deliberately rejects HTTP origins, wildcard hosts, service-role key placement, insecure DB/Redis and invalid proxy settings. Never dump the environment. |
| `/api/v1/ready` fails after release | Expected schema head 0019, DB and limiter; do not stamp head or drop revocations. Readiness does not test mail/provider login. |

## 11. Final acceptance gate

Phase 6 remains **PARTIALLY COMPLETED** until required live-provider cases are genuinely executed and any material provider-specific failure is fixed without weakening security. No production readiness, SMS delivery, global password-reset revocation, physical Android certification or hosting deployment is implied by this guide or a passing local suite.
