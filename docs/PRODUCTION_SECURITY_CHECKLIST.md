# Production security and privacy release checklist

Unchecked items are real release gates, not assertions that they are implemented. Automated local evidence is summarized in `../PHASE19_FINAL_REPORT.md`. No penetration-test, compliance certification or public-launch approval is claimed.

## Verified in code / local regression scope

- [x] Backend identity is signature/issuer/audience/expiry validated; application roles/status are read from the database, not trusted from JWT role metadata. Approved technician checks guard operational access.
- [x] Existing ownership/state/quote-approval tests retained; no deletion or weakening of negative authorization tests. Final-active-admin and self-review protections must remain enabled.
- [x] Existing auth cookies use HttpOnly, SameSite=Strict, host-only paths and production Secure `__Host-` names; BFF mutation checks include exact Origin, fetch-site and constant-time CSRF token comparison. Refresh/provider failures remain generic and uncached.
- [x] Exact Next host policy remains; backend gains configured TrustedHost protection and production startup configuration checks. HTTPS termination itself remains infrastructure work.
- [x] Production limiter requires enabled Redis + startup ping; existing outage tests fail closed. No untrusted all-network proxy configuration is permitted.
- [x] Safe generated request IDs, route-template-only access metadata and generic errors; default transport logs that include raw URLs suppressed. No request body/token/password/OTP/cookie/GPS fields added to logs.
- [x] Review-only refund path retained; no capture/refund/payment provider/ledger execution added. Phase13 files were not changed.
- [x] Existing media ownership, single-use upload reservations, size/type/signature checks, normalized images/EXIF removal, quarantine, download reauthorization and soft-delete/hold tests remain. These use local/test adapters, not cloud certification.

## Authentication and abuse: hosted verification required

- [ ] Approved Supabase asymmetric signing configuration, exact issuer/audience/JWKS, rotation and provider outage handling tested from the deployment environment.
- [ ] Password signup/login, explicit 6–8 digit **email-code** signup verification and recovery, resend/cooldown, expired/used/wrong code, refresh rotation/reuse, local/provider logout and authenticated provisioning checked on HTTPS with authorized accounts. This app does **not** implement a link callback or PKCE flow. Configure signup/recovery templates to display `{{ .Token }}`; do not advertise OAuth/magic-link login.
- [ ] Edge per-client auth limits and provider OTP abuse controls verified; BFF traffic does not preserve visitor IP to backend auth gate. Redis alone is not proof of a correct edge limit.
- [ ] No direct access to Next/API bypassing private ingress, no forged Host/Origin/forwarded headers accepted, no permissive credentialed CORS, cookies never sent to an unintended host. HSTS enabled only on HTTPS production hosts.
- [ ] Review CSP residual risk: production permits inline scripts/styles for current Next hydration; nonce hardening remains a separate validated change. No remote scripts/session replay introduced.
- [ ] Dependency vulnerability review and pinned/reproducible Python release artifact completed; frontend lockfile install audited. Local lint/build is not a supply-chain security review.

## Authorization and audit operations

- [ ] Bootstrap initial admin by an approved process; prove last-active-admin protection with actual staging accounts. No public/admin self-grant or technician self-approval.
- [ ] Audit privileged actions and meaningful reasons: verification decisions, role/status changes, assignment/reassignment, coverage switches, quote/customer decisions, support resolution, refund **review** decisions, media access/delete, notification retry and location reads. Review append-only retention/access and failed mutation visibility.
- [ ] Admin reason length checks are not semantic validation; operators must write specific evidence/reasons without credentials, unnecessary identity details or private internal notes in customer-visible fields.
- [ ] Keep unrelated technicians from precise booking addresses; verify assignment acceptance, active/approved/skilled/coverage eligibility, preference-window conflicts, completed/cancelled/withdrawn access and quote revision rules. A recurring preference is not real-time availability.
- [ ] Regression suites exercise sampled concurrency only. Profile revocation/coverage changes racing assignment and deadlock/load/failover require broader PostgreSQL review; do not claim exhaustive race freedom.
- [ ] Internal support/admin notes never leave staff views; exports and screenshots reviewed for disclosure. No unconditional audit table deletion.

## Location, notifications and private media

- [ ] Explain approximate discovery/service-area centers separately from precise booking location. Manual area/PIN and schematic map work without GPS, keys or tile consent.
- [ ] Explain/verify foreground booking-specific sharing: enable does not request GPS; a separate “Share current location once” tap does; pause/stop clear current coordinates; re-enable needs a fresh fix; no background watch/route history. Five-minute stale reads hide coordinates, but hiding is **not database erasure**.
- [ ] Approve and implement actual retention/purge scheduling for stale location rows and location-access audit records; no automatic location-retention worker is verified. Booking state/version change stops exposure but is not proof of physical deletion/backups erasure.
- [ ] Approve tile-provider privacy, attribution and origin restrictions; test actual configured maps without exposing private booking points to public discovery.
- [ ] Persisted notifications isolate recipients; security category cannot be disabled; retry claims use leases/token fencing and bounded attempts. Actual external email/SMS/push adapters, provider idempotency, signed callbacks, scheduler and delivery alerts remain unconnected.
- [ ] Do not run deterministic notification simulation worker on real production jobs or represent simulated `delivered` as an email/SMS receipt.
- [ ] Private storage/scanning selected and tested with least-privilege secrets, private ACLs, encryption, temporary access, safe downloads, malware quarantine and failure recovery. Current production storage/scanner remain **disabled**; no real identity documents may be collected through a pretend integration.
- [ ] Approve per-category retention, legal/active-claim holds, deletion requests, object/metadata consistency, operator cleanup cadence, failed purges and backup retention. Current development grace is not a legal policy; quarantine needs explicit review, not blind deletion.

## Incident response and rotation

- [ ] Named on-call security/operations contact, emergency stop-intake authority and private incident channel exist; verify a test alert and tabletop exercise.
- [ ] On suspected disclosure/compromise: stop intake and affected downloads/sharing, isolate ingress, preserve restricted audit/backup evidence, identify scope by safe request IDs, and notify accountable adult/business/security/legal owners. Do not post tokens or raw documents in incident chat. Assess legal notification duties with qualified counsel.
- [ ] Rotate compromised API/DB/Redis/provider credentials via secret manager, least privilege and tested rollout. Remove old credentials after rollback window where safe. Never add secrets to Git or logs.
- [ ] Auth compromise: revoke provider sessions/refresh tokens, rotate provider signing keys using the provider's overlap/cache instructions, force reauthentication and verify old sessions fail. Cookie clearing alone does not revoke all bearer tokens; account suspension must be enforced by DB status.
- [ ] Media signing-secret rotation invalidates download grants; reissue only after authorization. Re-key encrypted storage/backups by approved procedure; test decrypt/restore before retiring keys. Do not rotate mock financial credentials to imply payments exist.
- [ ] Post-incident restore, validation, customer/support communications and independent approval precede reopening. Document corrective actions and actual evidence.
