# Controlled staging and MVP release checklist — Phase21

**Current decision: A. NOT READY FOR STAGING.** Preparation/templates/local regression evidence do not establish a usable hosted environment. No deployment/onboarding/home visits/payment execution is authorized. Phases19/20 and Phases13–17 remain PARTIALLY COMPLETE.

Every hosted checkbox below is intentionally unchecked. Record safe evidence and the accountable approver; do not infer completion from code or mocks. Current local outcomes belong in `../PHASE21_FINAL_REPORT.md` and `BACKUP_RESTORE_VERIFICATION.md`.

## 1. Before any deployment

- [ ] Explicit authorization identifies isolated target, domain, responsible deployment/security/database owners and allowed synthetic accounts/data. No real customer/technician onboarding.
- [ ] Immutable reviewed application/dependency artifact, actual image build/boot, nonroot/read-only/CA acceptance and vulnerability/secret review. Python ranges/base-image digests are resolved into approved reproducible artifacts.
- [ ] Both production validators enforced before serving, exact HTTPS/host/CORS/project settings; no credentials in Git, bundles, images, URLs in logs or NEXT_PUBLIC variables. Filled env files are private/outside checkout. Runtime and DDL roles are separate.
- [ ] Approved hosted PostgreSQL fresh/0007-applied/0017→0018 upgrade, data/default/FK/index preservation and independent-session conflict behavior. 0007/0018 files match reviewed Phase20 compatibility policy; never stamp over errors.
- [ ] Hosted backup/PITR checkpoint and successful isolated restore, grants/constraints/application verification, measured recovery objectives; local dump/restore is supporting evidence only.
- [ ] Real authenticated TLS Redis shared limiter, startup/outage/recovery and edge per-client auth limits; no in-memory fallback or production simulation worker.
- [ ] Correct HTTPS ingress, valid CA/hostname, private API/Next bypass protection and forwarded-header trust; real secure-cookie/origin/CSRF checks through edge.
- [ ] Approved non-production Supabase project, templates/mail/signing/refresh/recovery tested; no invented callback/PKCE support. Authorized auditable first test-admin provisioning, no public self-grant.
- [ ] Monitoring/log sink and actual alert recipient verified by synthetic failure/recovery; on-call/stop-intake contact and incident runbook assigned.
- [ ] Media uploads/scanner explicitly disabled/excluded. If proposed for use, real private adapter + actual scanner/ACL/quarantine/delete/retention/restore verified first. No unnecessary identity-document collection.
- [ ] Optional maps remain off unless approved privacy/attribution/domain-restricted public key and consent behavior verified. Manual area/PIN is the supported unconfigured fallback.

## 2. Actual HTTPS staging smoke — synthetic accounts only

Use distinct approved customer A/B, technician A/B (pending/approved states) and admin test identities. Do not use real homes/contact details, cards/bank details, live providers or secrets in support notes. Record route/result/request-ID and verifier, not session credentials or private screenshots. No part of this hosted matrix was executed in Phase21 because the target/credentials are absent.

### Customer journey

- [ ] Open homepage, confirm six catalog categories load through actual BFF/API with no silent mock/availability claim. Browse service details and manual Pune area/PIN discovery; no GPS prompt on load.
- [ ] Register customer → real authorized test email-code receipt → verify → customer-only provisioning; reject expired/wrong/reused code; confirmed login/session; no admin/technician role from request metadata.
- [ ] Create a synthetic booking; duplicate submission/idempotency returns one record/history; view own booking and eligible technicians without implying live recurring-preference availability.
- [ ] Review latest itemized quote; approve or reject; stale/revised quote and out-of-order work transitions rejected. Rejection must not allow work to proceed or fake payment completion.
- [ ] View actual booking/visit statuses; customer B cannot access A's booking/address/quote/internal notes/media/location.
- [ ] Open HomePassport, appliance/warranty/claim records within supported scope; no unsupported real warranty/certification. Media remains disabled with clear safe failure, not a pretend upload.
- [ ] Create support request and review customer-visible replies; internal staff notes remain private; state transitions/audits preserved.
- [ ] Verify session refresh/logout, password recovery/revocation and suspended-account denial; cookie/Origin/CSRF/replay/provider-outage negative cases.

### Technician journey

- [ ] Register through fixed technician flow, verify approved test email, login; pending technician can complete own onboarding but cannot perform operational approved-tech actions or self-approve.
- [ ] Configure skills/coverage/recurring preferences; unrelated technician and customer cannot modify them. Preferences are not real-time availability.
- [ ] Admin explicitly reviews/approves synthetic onboarding with a meaningful audited reason; no government certification claim. Active+approved+skilled+coverage eligibility enforced.
- [ ] Receive only eligible booking; accept/reject assignment; unrelated/unaccepted technician cannot obtain precise address. Overlapping assignment is rejected, one history/audit persists.
- [ ] Update visit/work status within allowed order; current customer quote approval required; completion records truthful synthetic service data without financial execution.
- [ ] Location is optional: enable alone does not request GPS; separate one-fix gesture, pause/stop clearing, stale hiding, booking/version/assignment revocation. No background tracking redesign.
- [ ] Suspended/rejected/reassigned technician loses operational/private access; technician B cannot read A's unrelated work/history/media.

### Admin journey

- [ ] Login with approved test admin only; forged role metadata and customer/technician sessions cannot authorize admin routes.
- [ ] Review onboarding with meaningful reason/audit; reject as well as approve; no self-approval, final-active-admin and self-suspension protections remain.
- [ ] Manage synthetic booking/assignment with active approved skilled/coverage eligibility; no quote approval bypass or fabricated money movement.
- [ ] Review support/claims/refund **review** requests through allowed transitions. Refund review is not execution; no capture/refund/commission/payout/settlement/ledger change.
- [ ] Inspect audit events and real operational dashboard values derived only from synthetic records; no invented availability, scores, revenue, staff/customer counts or guarantees.
- [ ] Verify least-privilege media/location/internal-note inspection and audit visibility; all sensitive mutations authorized/audited.

### Shared regression and incident smoke

- [ ] Responsive/keyboard/focus/drawers/dialogs, reduced motion, no-JS critical content and sampled axe checks on actual HTTPS staging; manual screen-reader/real-device review.
- [ ] Backend both timezones + PG migration/concurrency/restore; frontend BFF/auth/security/API, TypeScript/ESLint/Prettier/Ruff/compile/build/browser suites. Record pre-existing failures separately; do not weaken tests.
- [ ] DB/Redis/provider outage produces safe errors, IDs and alerts, not secrets or auth bypass; retry/lease/dedup bounds hold; successful authorized recovery recorded.
- [ ] Actual connected-production Lighthouse runs under fixed presets/conditions; report every run/median, API failures and lab variance. 90 is a target, not permission to break access/functionality; field INP is separate.

## 3. Limited Pune MVP scope — requires additional real-world approval

- [ ] Limit initial categories to **AC repair, refrigerator repair, washing machine repair, RO repair, electrical, plumbing**. Do not activate other roadmap features or unsupported hazardous/emergency work.
- [ ] Qualified adult/business operator approves a small actual Pune area only after genuine provider coverage/safety/capacity and support capability are verified. No neighborhood, visit quota or availability is automatically claimed from a map center.
- [ ] Qualified legal/accounting/privacy/safety/insurance review approves terms, contracting entity, consent/retention/deletion (including backups), complaints/cancellations/warranties and incident duties. No automatic real onboarding/home visit.
- [ ] Review the fuller `PUNE_PILOT_CHECKLIST.md`; collect only necessary information. Staff verification is not government certification.
- [ ] Keep **Phase13 parked**. No real payment processing, capture/refunds/commissions/payouts/settlement or operational simulation. Offline/manual payments need a genuine receiving legal party, receipt/invoice route and dispute responsibilities agreed before a visit.

| Duty                   | Managed Mode, only if accepted by the named operator                                                                              | Connect Mode, only with approved referral arrangement                                                                                |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Service responsibility | Identified operator contracts to arrange/provide agreed work; named qualified performer, safety/quality/escalation responsibility | Identified independent provider contracts with customer; FixNear's limited referral role and screening limits disclosed              |
| Payment / invoice      | Customer pays the disclosed receiving legal party by the approved offline method; that party issues lawful receipt/invoice        | Customer pays the identified provider directly; provider issues applicable receipt/invoice; FixNear must not imply collection/escrow |
| Quote / work           | Current itemized quote and revisions require customer approval; no operational shortcut                                           | Same customer approval record; does not transfer or guarantee provider obligations                                                   |
| Warranty / complaints  | Only genuinely offered issuer/coverage/terms; named complaint handler/operator responsibility                                     | Only actual provider/manufacturer warranty; named handoff/escalation, with platform responsible for its own duties                   |

Do not silently mix modes, invent guarantees or disclaim statutory obligations through labels. Appropriate adult and qualified professional oversight is mandatory for real registration/contracts, onboarding/home visits, business operations, finance/legal and safety decisions.

## 4. Release decision evidence

Select **exactly one** after the corresponding actual evidence/approvals exist:

- **A. NOT READY FOR STAGING** — current: hosted target/auth/Redis/ingress/monitoring/backup and deployment access are absent/unverified; local preview is not enough.
- B. READY FOR CONTROLLED STAGING — only after infrastructure, guarded artifact, authorized synthetic HTTPS journeys, isolation/monitoring/recovery and operator approval pass; still not real-user approval.
- C. READY FOR LIMITED, SUPERVISED PILOT — only after bounded real-world legal/adult/provider/support/privacy/service/payment responsibilities and actual rollout approval also pass.
- D. READY FOR PUBLIC MVP RELEASE — only after full operational/security/reliability/public-scope signoff; never inferred from green local tests.
