# MiFounders private-beta runbook (v0.9 readiness)

**Status: NOT READY / NOT STARTED.** This is an internal checklist, not authorization to recruit testers, deploy publicly, or process real customer data. The current build is `0.9.0-dev`, unreleased. No beta cohort, support rotation, production endpoint, provider account, or production data exists in this environment.

## Hard go/no-go gates

Do not invite participants until all applicable gates have named owners, test evidence, and approval:

- [ ] PostgreSQL 0001–0028 clean install and supported upgrade under a least-privilege app role; migration matrix, transaction/rollback/concurrency tests. (The exact supported range must match the release candidate.)
- [ ] CI run on the actual repository; reproducible build/deploy/rollback on an isolated staging environment. Run the hardened `app.staging_preflight` and retain its redacted result.
- [ ] HTTPS, trusted proxy/header configuration, secure cookies, CSP, same-origin checks, SMTP sandbox, recovery and invitation links validated in staging.
- [ ] Independent security/privacy review. No open critical/high findings. Document data classes, retention/deletion, incident response, support contact, and vulnerability disclosure.
- [ ] Backup/PITR configured and a restore drill passed. Metrics/alerts, redacted logs, access review, and an operator kill/rollback path are in place.
- [ ] Cross-browser and accessibility pass for critical onboarding, workspace, task, sales, governance, export and account flows; critical usability defects resolved.
- [ ] Beta terms and privacy notice reviewed by an authorized person; consent, cohort size, feedback channel, support coverage, and incident escalation are explicitly approved.
- [ ] AI provider remains disabled unless separately reviewed and approved. If enabled, the preflight requires a private HTTPS LiteLLM endpoint, scoped virtual key, recorded provider/privacy review, approved data notice and configured budgets. No model or external action execution is authorized by the preflight alone.

## Safe cohort operations (only after go approval)

1. Use a small, named, opt-in cohort and a staging environment with an explicit feature flag. Never use fabricated analytics as beta evidence.
2. Give testers a capability/limitations statement: workflows are manual records, AI planning is optional and off by default, no agent execution or integrations are active, and opportunity values are user-entered estimates—not revenue or accounting.
3. Provide data export, support instructions, incident contact, account recovery steps, and a process to request deletion. Confirm a tested deletion/retention policy before collecting real data; the current implementation does not offer complete account/workspace deletion.
4. Review sign-in abuse, audit events, permission-denied errors, reliability, support tickets, and feedback at a defined cadence. Avoid collecting unnecessary prompt/content telemetry.
5. On a suspected security incident: disable beta access/affected features, preserve restricted evidence, notify the named incident owner, follow the approved response procedure, and do not improvise public communications.
6. Stop/go decision must be recorded with evidence. No public links, broad invitations, or marketing claims are authorized by this runbook.

## Current local evidence and limitations

- 58 SQLite API tests pass locally (one upstream deprecation warning), including concurrent invitation create/accept/revoke races, expired-invite reissue, the viewer read-only matrix, audited workspace rename, migration idempotency with the pending-invitation unique index, export secret/tenant scanning, and the generic 500 body. SQLite upgrade smoke passes through 0012. The scripted Chromium/local-SMTP smoke could not run here because the `playwright` Python module is absent. Manual checks in a real Chromium browser covered the new detail views, task/project edit, project status history, 390 px layout and Escape handling with zero console errors; that is not a substitute for the scripted suite or an accessibility review.
- Controlled Chromium/local-SMTP smoke covers account flows, planning, workflow approvals, business/task, project/SOP, sales, workspace search/export, session controls, governance, invitation, and self-leave flows. SMTP is a local capture sink only.
- Workspace JSON export exists; complete account/workspace deletion, retention schedules, and the operational data-subject request process remain open.
- PostgreSQL migration/test validation for 0005–0012, actual CI, staging deployment, production SMTP, accessibility audit, security review, operations drills, and cohort support are not completed. No browser was available for this run, so the accessibility and keyboard changes were reviewed by reading the markup and scripts, not by observation.

**Go/no-go: NO-GO** until required gates are closed by an authorized operator and the exact candidate artifact has been validated.\n\n## Additional staging security evidence\n\nSee `STAGING_SECURITY_PREFLIGHT.md` for the strengthened fail-closed environment checks and dedicated test coverage. Passing these checks is configuration evidence only, not a substitute for DNS/TLS, database reachability, secret-manager, privacy, security, or operational review.\n