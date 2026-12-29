# MiFounders — remaining work through v0.9

**Current build:** `0.9.0-dev`, unreleased. **Beta status: NO-GO.** The user asked for development through v0.9; this register tracks what is implemented locally versus what requires more code or unavailable external authorization/services. No checklist completion implies an official release.

## Completed locally in the current working tree

- v0.2–v0.4 foundations: account verification/reset, invitation lifecycle, audited governance role specs, independent review/publish, tenant checks, and offline policy tests.
- v0.3 increment: business profile create/edit, tasks with due date/member assignment, tenant-scoped contacts/manual opportunities, basic owner-managed projects, versioned SOP draft/publish/archive, owner-only organization transfer and self-service leave.
- v0.5/0.6 increments: planning preview/commit with optional disabled-by-default gateway; durable non-executing plans, cancellation, payload-bound review.
- v0.7/v0.8 increments: responsive navigation, cross-record workspace search, sales/operations UI, record-count analytics with non-revenue caveats, session inventory/rotation/revoke-others, tenant-scoped workspace JSON export, DB/migration readiness probe and governance controls.
- v0.9: internal no-go runbook in `docs/PRIVATE_BETA_RUNBOOK.md`; no beta operations or recruitment performed.
- Current local validation (2026-12-09 rerun of this tree): 58 SQLite tests pass (one upstream Starlette/AnyIO deprecation warning), including concurrent invitation create/accept/revoke races, expired-invite reissue, the viewer read-only matrix, audited workspace rename, migration idempotency with the pending-invitation unique index, export secret/tenant scanning and the generic 500 body; SQLite upgrade smoke passes through **0012**; the scripted Chromium/local-SMTP smoke was not rerun because the `playwright` module is absent here, but manual Chromium checks of the new detail/edit flows passed; controlled Chromium/local-SMTP smoke passes account/email, planning/approval/workflow/search, task notes/status/filters/dependency add+remove, business milestones/history, project status/history, SOP revisions, audited CRM deletion, export/session/governance, invitations/self-leave, and 390px layout with zero uncaught JS errors. `node --check` for both app scripts, Python compileall, and `git diff --check` pass. SMTP is local capture only; AI transport is mocked; no provider was contacted. `pip check` passed on the final tree: no broken requirements found.

## P0 — unresolved v0.2 security/release gates

- [ ] Run actual GitHub Actions on the authorized repository and capture result.
- [ ] On a Docker-capable host: Compose config/build/start/health/restart/persistence/shutdown, non-root app, migration and secret injection tests.
- [ ] Controlled staging: HTTPS/trusted proxy, secure cookies, CSP/origin, SMTP sandbox delivery/link behavior, error/replay/rate-limit paths.
- [ ] PostgreSQL clean install and upgrades including migrations 0005–**0012**, least-privilege owner and superuser cases, rollback and concurrent startup. Migration 0012 uses a partial unique expression index; it is verified on SQLite only and is **untested on PostgreSQL** here (no server). Earlier PG evidence predates these migrations.
- [ ] Independent security/privacy review; track findings and resolve high-risk issues. Decide whether PostgreSQL RLS is needed and document role/superuser bypass assumptions.
- [ ] Decide/implement MFA/SSO and account lifecycle (email change, account closure, recovery-support policy); session rotation/revocation now exists but is not a substitute.
- [ ] Cross-browser/mobile/keyboard/screen-reader/contrast/reduced-motion accessibility review.

## P1 — v0.3 core business operations

- [x] Membership ownership transfer and self-leave, including audit and final-organization session revocation.
- [x] Business profile details (description/objective/owner/target date); task due date and member assignment.
- [x] Tenant-scoped contacts and manually entered sales opportunities with stages and optional estimated values. Values are not accounting data or recognized revenue.
- [x] Task comments/notes are tenant-scoped, audited, readable by workspace members, viewer read-only, counted on task rows, and included in export.
- [x] Business milestones/create-update-delete, task dependencies with cycle/tenant checks, status/assignee/priority/due-before filters, and project status history are implemented and API/browser-tested.
- [x] Basic owner-managed projects and numbered SOP draft/publish/archive records are implemented and browser-tested; they do not execute automation.
- [ ] Add deeper project lifecycle/activity and document access/retention controls before broader real-data use.
- [x] Invitation expiry handling (listing, revocation, acceptance), replay, email binding and verified acceptance for accounts created after invitation are covered. A regression now covers acceptance for an already-registered, verified account and rejects an expired invitation.
- [x] Concurrent invitation create/accept/revoke race tests, double revoke, and expired-invitation reissue are covered at the API and database level (partial unique index, migration 0012). Pre-existing-account acceptance was already covered; browser UX coverage for that journey is still not rerun in this environment.
- [x] Owner/admin contact and opportunity deletion is implemented, audited, tested, and exposed in the UI; deleting a contact unlinks but preserves its opportunities. Workspace JSON export includes these records.
- [ ] Decide/implement merge, bulk deletion, and end-to-end retention/deletion semantics; account/workspace deletion and deletion propagation remain absent.

## P2 — v0.4 governance / v0.5 planning

- [x] Role version governance and capability proposals; they grant no runtime rights.
- [x] Optional server-side gateway is disabled by default; per-request consent, objective-only input, bounded schema, timeout, daily quota, safe errors.
- [ ] Select/approve provider and data-processing terms, privacy notice, allowed data classes, retention/training/residency, cost ceilings and failure policy before any real request.
- [ ] Add provider-specific prompt-injection/refusal/privacy evaluation, real sandbox outage/cost checks, usage monitoring and independent review.
- [ ] Keep tools/agent execution disabled pending separate runtime identity/grant architecture and security approval.

## P3 — v0.6 safe workflows

- [x] Idempotent durable plan records, cancel-before-start, payload-hash-bound 24-hour review; no dispatcher or side-effect executor.
- [ ] Collect actual workload/SLO/deployment information, compare and select queue/workflow technology.
- [ ] If execution is later authorized: sandbox providers, least-privilege grants, exact payload approval, deduplication, retries, timeout, cancellation, dead-letter/recovery, operator kill switch and side-effect tests.

## P4 — v0.7 integrated product experience

- [x] First working Founder HQ/planning, governance/workforce, approval/workflow and manual sales CRM views; business profile and task due-date/assignment UI.
- [ ] Replace remaining division placeholders with real, supported workflows; no fake finance/analytics, connected integrations, or agent execution claims.
- [x] Global search covers tasks, businesses, contacts, opportunities, projects, SOPs, approvals, and saved workflow plans; controlled browser smoke verifies approvals and plans are found.
- [x] Contacts and opportunities now have inline edit modals; the shell shows a loading state (`aria-busy`), a retryable load-error panel, a read-only notice for viewers, a skip link, `aria-current` navigation, Escape handling for the mobile sidebar, and reduced-motion styles.
- [x] Linked detail dialogs exist for tasks, contacts, opportunities, projects, procedures, businesses, approvals and saved plans, with task/project edit modals, contact-to-opportunity links, a six-step onboarding panel, and People & Teams and Marketing Studio panels built from stored records. Edit actions follow server role rules.
- [ ] Complete the responsive/mobile and accessibility matrix. Onboarding, workspace rename/create and the 390 px layout are implemented and checked manually in Chromium.

## P5 — v0.8 production hardening

- [x] Browser session list, current-session rotation, revoke-other-sessions; membership-scoped JSON workspace export excludes credential/session hashes and is no-store.
- [ ] Define and implement complete data retention, account/workspace deletion, deletion propagation and recovery policy. Export exists; deletion does not.
- [ ] Threat model, RLS/tenant isolation, data classification, KMS/secret/key rotation, encryption, privacy and retention review.
- [ ] Build reproducible CI/deploy/rollback, SBOM/dependency/license/container scanning, supported runtime matrix, PostgreSQL pooling/index/resource review.
- [ ] Configure backups/PITR and pass restore/DR drills with named recovery targets.
- [ ] Add redacted structured logs, metrics/traces, alerts, audit retention, incident/vulnerability and support playbooks; run load/resilience tests.

## P6 — v0.9 private beta (NO-GO)

- [x] Internal go/no-go runbook at `docs/PRIVATE_BETA_RUNBOOK.md` records limitations, required gates, and safe cohort operations.
- [ ] Obtain explicit authorization for a small opt-in cohort, feature flag, onboarding/terms/privacy notice, named support owner, feedback channel and incident contact.
- [ ] Deploy to controlled staging; close security/accessibility/backup/rollback/support gates; test export and deletion process end to end.
- [ ] Only use real data with approved consent and data minimization. Keep model provider and all external actions disabled unless separately approved.
- [ ] Record evidence-based go/no-go; no cohort, public endpoint, marketing claim or beta success metrics until actually observed.

## Blocked by external environment or authorized decision

- GitHub CI requires an authorized repository and actual workflow run.
- PostgreSQL 0005–0012 (including the 0012 partial unique index), Docker/Compose and staging deployment require those services/credentials and an authorized test environment.
- Production-grade SMTP/proxy/TLS requires sandbox provider/domain and controlled staging.
- Independent penetration/security/privacy assessment requires an authorized qualified reviewer.
- AI provider activation requires provider selection/contract and privacy/data policy approval. It remains disabled; no calls have been made.
- Beta participation/support requires explicit approval, named humans and incident ownership; this is not something to simulate in code.

## Ownership: what Freebuff can do versus what needs you/operators

### Freebuff can continue in the supplied repository without external access

- Continue remaining self-contained v0.3/v0.7 gaps: richer project/SOP detail and access/retention semantics; broader consistent loading/error/permission states; onboarding/workspace UX; supported division workflows; invitation race/pre-existing-account journey coverage; and accessibility checks. Business milestones/history, task dependencies and filters, and project status history are now implemented. Do not fabricate finance, integration, or performance data.
- Invitation race tests, workspace rename, inline contact/opportunity edits and loading/error/read-only states are done. Remaining local work: deeper linked detail views, browser UX coverage for pre-existing accounts (needs a working browser), supported division workflows, and further tenant/authorization/export/failure-path tests.
- Reconcile roadmap/backlog checkboxes and accurately report attempted checks; probe PostgreSQL/Compose/browser tooling but do not pretend a missing service was tested.
- Implement only local, reversible features whose data semantics are already clear. For account/workspace deletion, retention, legal/privacy, provider data policy, and workflow execution, surface options and wait for the owner/qualified reviewer instead of choosing policy.

### You or an authorized operator must supply/decide before those gates can close

- **Product/privacy decisions:** account closure and email-change semantics; data retention and deletion propagation; allowed data classes and privacy notice; whether MFA/SSO is in scope; whether PostgreSQL RLS is required; which divisions/features are truly in the v0.9 acceptance scope.
- **Provider/integration decisions:** choose/approve any model or external integration, review its contract/data residency/training/retention terms, set budget and allowed data, and explicitly authorize any real provider test. Keep AI disabled until then.
- **Infrastructure access:** authorized GitHub repository/workflow access; PostgreSQL service/credentials; Docker/Compose host; staging domain, TLS/proxy config, SMTP sandbox/domain, secret manager, and an approved deployment window. Never paste production secrets into Freebuff; use safe test credentials via approved secret handling.
- **Independent human gates:** qualified security/privacy assessment; accessibility review where specialist coverage is needed; beta terms/privacy review; named support and incident owners; opt-in cohort approval and explicit go/no-go. Freebuff cannot impersonate these reviewers or approve/recruit the cohort for you.
- **Operations:** set recovery-time/data-loss targets, retention/audit policy, backup/PITR service, restore drill owner, monitoring/alert recipients, incident/vulnerability response contacts, and rollback authority.

Until these inputs exist, Freebuff should finish feasible repository-only work, record precise blockers and reproducible next commands, and leave external gates open—not stop all development and not claim readiness.

## Artifact/release policy

Keep released v0.1/v0.2 artifacts unchanged. `0.9.0-dev` describes the current local development target only. Do not tag, publish, invite participants, enable a provider, or call the beta ready until the exact candidate artifact passes the applicable roadmap gates and release authorization is explicit. Refresh private snapshots only after the tree stabilizes; no public sharing links by default.