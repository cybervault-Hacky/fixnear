# Final MVP launch checklist — Phase22

**Decision: A. NOT READY FOR STAGING.** Engineering verification is not deployment or real-world launch approval. Final counts/commands: `../PHASE22_FINAL_REPORT.md`. Current accountable-role/action/verification register: `OPEN_RELEASE_BLOCKERS.md` (C01–L01, V01–V13). Empty boxes are **not completed**.

## 1. Freeze and preservation

- [x] Keep current branch/HEAD and all inherited modified/untracked/deleted work; no stage/commit/push/deploy or branch switch.
- [x] No application, migration, payment/ledger, location, design, dependency or test change in Phase22. Four requested documentation files only; exact final hash check is in the report.
- [x] Freeze to **AC repair, refrigerator repair, washing machine repair, RO repair, electrical and plumbing**; Pune-first limited, verified coverage only. A discovery center/PIN is not actual staffed availability.
- [x] Phase13 parked: no real capture/refund/commission/payout/settlement, no simulated finance presented as live. Phases13–17 remain PARTIALLY COMPLETE.
- [x] Exclude AI, SkillPass, parts marketplace, Android, multi-city and new visual/feature expansion.
- [x] Production uploads/scanner and external notification delivery remain disabled; manual area/PIN fallback remains. No fake providers, credentials, bookings, availability, scores, certifications or guarantees.
- [ ] Named operator approves bounded service area, actual provider capacity, intake cap/hours and accepted exclusions. No automatic onboarding/home visit.

## 2. Verified locally — necessary, not sufficient

The final report records actual final PASS/FAIL counts for each run, not checkboxes implying hosted acceptance.

- [x] Complete backend UTC + Asia/Kolkata, using real disposable PostgreSQL and actual dump/restore clients; migration/constraints/independent-session races/backup/restored application checks included.
- [x] API/Auth/BFF contracts, TypeScript, ESLint, frontend formatting and production build.
- [x] Ruff lint and Python compilation; whole-backend formatting tracked separately as inherited debt, never mass-reformatted to hide a gate.
- [x] Full browser suites UTC + Asia/Kolkata: **244 passed per timezone**, including automated accessibility/responsive/reduced-motion cases; not manual assistive-device certification.
- [x] Serial production Lighthouse measured and reported, not a target-score pass: final medians **78 mobile / 71 desktop**, all12 initial/final samples retained. Connected staging performance remains blocked; no optimization or90+ claim.

## 3. Required for controlled staging — currently BLOCKED / NOT RUN

Use private authorized test infrastructure only. Existing `PRODUCTION_ENVIRONMENT_SETUP.md`, `STAGING_DEPLOYMENT_GUIDE.md`, `BACKUP_RESTORE_VERIFICATION.md`, `deploy/staging/*.env.example` already describe precise configuration. Do not invent another competing deployment configuration.

- [ ] Authorize real frontend/backend hosting and restricted HTTPS ingress; exact origins/hosts, internal API isolation, trusted proxy overwrite and edge per-client auth limits. **H01/H02, V04/V05**.
- [ ] Actual Docker image build/start/missing-secret rejection/migration/health/internal-network/log-secret/SIGTERM acceptance. Docker absent here ⇒ **NOT RUN**, not static-test certification. **H01, V04**.
- [ ] Privately configure authorized Supabase test project/signing/JWKS/mail code templates; actual signup/verify/login/logout/recovery/expiry/refresh/role/suspension tests. **C01, V01: UNVERIFIED**.
- [ ] Approved hosted PostgreSQL/runtime+DDL roles/CA/pools and fresh+incremental migration/data checks; representative encrypted backup/PITR/isolated restore measured against approved recovery objectives. **C02, V02/V03**.
- [ ] Authenticated TLS Redis/shared counters/real outage503/recovery; no in-memory fallback. **H02, V05**.
- [ ] Real probes/log sink/alert receiver/on-call primary+deputy and incident/recovery drill; private data absent from edge/DB/application/sink evidence. **H03, V06**.
- [ ] Reviewed immutable artifact/dependencies/base images/CSP/security residuals/capacity. **H06, V10**.
- [ ] Actual HTTPS synthetic customer/technician/admin matrix: create/cancel/dedup, eligibility/assignment, quote approve/reject/revision, ordered work status, HomePassport/warranty/support, internal-note privacy, audit, final admin, unrelated/suspended ownership denial. **H05, V08**.
- [ ] Cookies Secure/HttpOnly/Strict/__Host-, CSRF/exact Origin/host and provider/key/DB/Redis failure negatives through the actual stack. Browser↔BFF paths remain relative, never browser localhost.
- [ ] Keep media/scanner/maps/external delivery excluded unless separately authorized/implemented/verified; verify safe disabled behavior. **M02–M04, V12/V13**.
- [ ] Target keyboard/focus/no-JS/reduced-motion/manual screen-reader and real-device checks; repeat connected-production Lighthouse under recorded conditions. **H05/M01, V08/V11**.
- [ ] Release owner records evidence, bounded residual-risk approval and explicit staging authorization. No real-user authority implied.

## 4. Additional requirements before a supervised Pune pilot

- [ ] Appropriate qualified adult/business operator and legal/accounting/privacy/safety professionals approve real onboarding/home visits/contracts/business registration/finance/compliance. **C03**.
- [ ] Name receiving/contracting party, actual provider, quote/cancellation/complaint/warranty obligations and escalation; explicitly choose Managed or Connect responsibilities per request. **C03, V09**.
- [ ] Vetted active approved skilled coverage-eligible technicians, actual willingness/time slot and dispatch/support capacity confirmed by people; recurring preferences are not real-time availability. No unnecessary identity-document collection.
- [ ] Approved terms/consent/acceptance evidence and cross-system retention/deletion/hold/backup policy; perform synthetic deletion/restore drill. Existing signup checkbox is not a persisted legal acceptance record. **H04, V07**.
- [ ] Lawful offline/manual payee and receipt/invoice/dispute responsibility agreed; no platform custody/escrow/refund promise or Phase13 execution. **C03**.
- [ ] Support channels genuinely staffed; cancellation/no-show/technician incident/warranty/notification failure/stop-intake tabletop passes. **H03/C03**, `CONTROLLED_PILOT_OPERATIONS.md`.
- [ ] Explicit written supervised-pilot authorization with named stop/reopen authority and bounded actual area/capacity/hours; public release remains unauthorized.

## 5. Decision discipline

Current selected outcome is **A. NOT READY FOR STAGING.** Advance only on recorded evidence and appropriate approvals. Green local tests do not establish hosted Auth, Docker, ingress, monitoring, recovery, human support, lawful terms or real provider capacity. No automatic deployment/publication or onboarding follows from this checklist.
