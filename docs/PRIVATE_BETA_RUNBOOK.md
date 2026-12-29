# MiFounders private-beta runbook (v0.9 readiness)

**Status: NOT READY / NOT STARTED.** This is an internal checklist, not authorization to recruit testers, deploy publicly, or process real customer data. The current build is `0.9.0-dev`, unreleased. No beta cohort, support rotation, production endpoint, provider account, or production data exists in this environment.

## Hard go/no-go gates

Do not invite participants until all applicable gates have named owners, test evidence, and approval:

- [ ] PostgreSQL 0001–0012 clean install and supported upgrade (0012 adds a partial unique expression index and is SQLite-verified only), least-privilege app role, transaction/rollback/concurrency tests.
- [x] GitHub Actions validation on the actual repository: SQLite, controlled Chromium/local-SMTP, PostgreSQL 17, staging Compose contract, application/worker Docker build, staging preflight, and pinned dependency audit passed on the reconciled integration candidate. Re-run against every exact release candidate. Reproducible deployment/rollback on an isolated staging environment remains open.
- [ ] HTTPS, trusted proxy/header configuration, secure cookies, CSP, same-origin checks, SMTP sandbox, recovery and invitation links validated in staging.
- [ ] Independent security/privacy review. No open critical/high findings. Document data classes, retention/deletion, incident response, support contact, and vulnerability disclosure.
- [ ] Backup/PITR configured and a restore drill passed. Metrics/alerts, redacted logs, access review, and an operator kill/rollback path are in place.
- [ ] Cross-browser and accessibility pass for critical onboarding, workspace, task, sales, governance, export and account flows; critical usability defects resolved.
- [ ] Beta terms and privacy notice reviewed by an authorized person; consent, cohort size, feedback channel, support coverage, and incident escalation are explicitly approved.
- [ ] AI provider remains disabled unless separately reviewed and approved. No tools or external action execution in this build.

## Safe cohort operations (only after go approval)

1. Use a small, named, opt-in cohort and a staging environment with an explicit feature flag. Never use fabricated analytics as beta evidence.
2. Give testers a capability/limitations statement: workflows are manual records, AI planning is optional and off by default, no agent execution or integrations are active, and opportunity values are user-entered estimates—not revenue or accounting.
3. Provide data export, support instructions, incident contact, account recovery steps, and a process to request deletion. Confirm a tested deletion/retention policy before collecting real data; the current implementation does not offer complete account/workspace deletion.
4. Review sign-in abuse, audit events, permission-denied errors, reliability, support tickets, and feedback at a defined cadence. Avoid collecting unnecessary prompt/content telemetry.
5. On a suspected security incident: disable beta access/affected features, preserve restricted evidence, notify the named incident owner, follow the approved response procedure, and do not improvise public communications.
6. Stop/go decision must be recorded with evidence. No public links, broad invitations, or marketing claims are authorized by this runbook.

## Current evidence and limitations

- The reconciled application integration candidate passed the full GitHub Actions matrix: SQLite suite, controlled Chromium browser journey with local SMTP capture, PostgreSQL 17 integration suite, staging Compose contract, and application/worker Docker build.
- The staging security workflow passed fail-closed preflight tests and the pinned dependency audit.
- The integration PR was merged into `main`. The CI evidence applies to the tested integration candidate; rerun the full matrix on the exact commit selected for any staging release.
- No staging service has been deployed. There is no verified public HTTPS origin, production SMTP delivery, managed secrets configuration, backup/PITR configuration, or rollback rehearsal.
- No independent security/privacy review, specialist accessibility sign-off, load/resilience test, or restore drill has been completed.
- Complete account/workspace deletion and end-to-end retention/deletion propagation remain open. Legal hold and retention visibility controls do not establish that all deletion obligations are met.
- Paid AI provider execution, Arena AI, live Whop checkout/payout/refund actions, external publishing, and CRM outreach remain disabled. CI does not authorize external side effects.
- No beta cohort, named support rotation, incident contact, beta terms/privacy notice approval, or founder go decision exists.

**Go/no-go: NO-GO** until required gates are closed by an authorized operator and the exact candidate artifact has been validated.