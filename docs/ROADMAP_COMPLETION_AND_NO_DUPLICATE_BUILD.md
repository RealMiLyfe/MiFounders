# MiFounders — Consolidation and Completion Roadmap

**Status date:** 2026-12-25  
**Scope:** MiFounders repository only. Do not modify MiLyfe runtime or unrelated projects.  
**Source of truth:** `mifounders/swarm-wave-1` integration branch and its source files. Dropbox design papers are requirements/reference material, not proof that implementation exists.

## Operating rules

1. Do not rebuild existing capabilities listed under "Implemented foundations".
2. Extend the existing FastAPI application, database-backed worker, registries, tool gateway, finance ledger, and shared record model unless a documented architecture decision proves replacement is necessary.
3. Do not merge stacked PRs #2, #7, #10, #11, #12, or #13 unchanged into the integration branch. Their migration numbers and implementation history overlap the integrated stack. Reconcile only unique missing changes using new forward-only migration numbers.
4. Keep paid provider execution and Arena AI execution disabled until cost, privacy, and approval gates are satisfied.
5. No production deployment, beta opening, or merge to the default branch without explicit release approval.
6. Every work item must be classified as implemented, incomplete, blocked, or new before coding.

## Implemented foundations — do not rebuild

- Standalone MiFounders FastAPI application; SQLite development/test support and PostgreSQL 17 integration.
- Authentication/session protections, workspace authorization, CSRF/origin protections, audit-backed business operations.
- Twelve versioned founding-agent specifications and twelve division workflow definitions.
- Agent registry, role-scoped capability grants, tool allowlist and six registered tools.
- Durable workspace-scoped jobs, payload-bound approvals, idempotency, leases, retries/backoff, expired-lease recovery, dead-letter handling, job audit chain.
- Worker process heartbeat and bounded lease renewal.
- Parent/child specialist delegation with source/target permission checks, bounded depth/children, required-specialist completion handling and lifecycle audit.
- Metered LiteLLM-compatible provider gateway with budget/credit reservation, provider usage settlement, ledger expense posting and job-keyed output receipts. Provider catalog remains disabled.
- FIN-1 double-entry ledger and finance audit; FIN-2 authoritative AI cost meter and budgets; FIN-3 source-aware credit lots, reservations, expiry/refund controls; FIN-4 monetization revenue recognition events.
- Whop sandbox adapter, signed webhook verification, event deduplication, entitlement/credit processing, refund/dispute controls and payout records. End-to-end sandbox acceptance is not evidenced.
- Core shared records and surfaces for workspaces, tasks, projects, SOPs, contacts, opportunities, milestones, approvals, finance and operations.
- Retention scheduler, workspace-scoped export, legal-hold foundation and backup/restore runbook.
- Docker Compose staging stack definition, fail-closed preflight and invite-only beta controls. This is not a deployed staging environment.

## Phase 1 — Consolidate and stabilize

**Current workstream:** `mifounders/phase1-stabilization`  
**Base:** `mifounders/swarm-wave-1`

- [x] Replace the hard-coded 37-migration test assertion with comparison against the registered migration set. This avoids repeating the same stale count after future forward-only migrations.
- [ ] Run the complete exact-head CI pipeline: SQLite, Chromium/local-SMTP browser regression, PostgreSQL 17, Docker application/worker builds, cleanup and security checks.
- [ ] Investigate and resolve any new failures; do not weaken tests to obtain a green run.
- [ ] Reconcile PR #1 source import and PR #14 integrated Wave 1 as the primary integration sequence.
- [ ] Compare stacked PRs #2, #7, #10, #11, #12 and #13 for unique changes only; do not merge their old migration histories unchanged.
- [ ] Reconcile migration files, README, implementation ledger, roadmap, release notes and Dropbox handoff to one verified state.
- [ ] Establish an authoritative feature inventory with file/route/schema/test evidence for each division.

**Exit criteria:** exact-head CI green; migration sequence conflict-free; one authoritative integration branch; no duplicate implementation backlog.

## Phase 2 — Prove the operating engine end to end

- [ ] Demonstrate a real workspace-scoped journey from authentication to venture/business record creation.
- [ ] Generate a division workflow and parent job; create specialist child jobs from generated plans.
- [ ] Verify capability enforcement, approval binding, workspace isolation and version checks at every execution boundary.
- [ ] Execute only approved deterministic tools; verify task/record writes, output receipts and audit events.
- [ ] Exercise retries, duplicate delivery, worker crash, expired lease, cancellation, required-child failure and recovery.
- [ ] Verify finance postings and usage attribution for any metered test path without activating paid providers.
- [ ] Add repeatable integration tests and a documented operator acceptance procedure.

**Exit criteria:** one repeatable, audited business workflow with verified success and failure recovery.

## Phase 3 — Complete the 12 divisions using shared foundations

For each division, map existing routes, templates/components, APIs, database tables, agent workflow, permissions and tests before adding code. Mark every Dropbox screen ID as implemented, partial, missing, or intentionally deferred.

- [ ] Founder HQ — complete command center, cross-division priorities, decisions and ownership.
- [ ] Venture Studio — venture lifecycle, opportunity evidence, validation experiments and venture records.
- [ ] Business Builder — end-to-end business setup, operating model and launch execution.
- [ ] Financial Command — reconciliations, operational finance workflows, budgets and verified drill-down reporting.
- [ ] Marketing Studio — campaign/content lifecycle, approval and channel measurement foundations.
- [ ] Sales & Growth — complete CRM pipeline, customer follow-up, activity and conversion lifecycle.
- [ ] Operations Center — reusable SOP/process lifecycle, work assignment, dependencies and operational reviews.
- [ ] People & Teams — organization chart, directory, assignments, role boundaries and onboarding.
- [ ] AI Workforce — specialist tools, versioned output contracts, evaluations, quality and cost reporting.
- [ ] Automation Engine — configurable triggers, conditions, actions, schedules, approval gates, run history and recovery.
- [ ] Legal & Governance — policy administration, access reviews, retention/deletion workflows, legal holds and audit operations.
- [ ] Intelligence & Analytics — shared metric definitions, cross-division reporting, data-quality caveats and source-record drill-downs.

**Exit criteria:** every division has a useful, tested business journey—not merely a navigation entry or workflow description.

## Phase 4 — Complete AI and finance acceptance

- [ ] Expand only the division-specific tools justified by approved workflows and least-privilege scopes.
- [ ] Replace the shared model summary/recommendations output contract with versioned per-agent output schemas where needed.
- [ ] Add agent evaluation fixtures, quality scoring and regression gates.
- [ ] Define bounded autonomous orchestration policy, escalation, budgets, cancellation and human oversight.
- [ ] Evaluate a free local/open-weight inference backend; no paid credentials required for this investigation.
- [ ] Keep all paid provider catalog entries disabled until explicit approval and live cost controls are verified.
- [ ] Keep Arena AI disabled until privacy terms and model-level cost attribution are accurate and accepted.
- [ ] Complete Whop sandbox checkout, webhook, entitlement, cancellation, refund, dispute and payout/reconciliation drills.
- [ ] Approve plan allowances, expiry, upgrade/downgrade and refund-after-spend policies before enabling them.
- [ ] Complete bank statement reconciliation and payout reversal workflows.
- [ ] Keep advertising, marketplace checkout, seller payouts and venture distributions disabled until contracts, tax/legal review and settlement operations are complete.

**Exit criteria:** AI and financial controls pass documented acceptance without unapproved paid usage or real-money movement.

## Phase 5 — Privacy, security and operational readiness

- [ ] Implement encrypted off-host backups and prove isolated restore.
- [ ] Set and test recovery point/time objectives.
- [ ] Implement full account/workspace deletion with lawful financial-record preservation and retention propagation.
- [ ] Complete legal-hold creation/release approval and evidence trails.
- [ ] Add operational alerts, log aggregation, queue-depth monitoring and incident ownership.
- [ ] Decide MFA/SSO requirements and implement the approved scope.
- [ ] Run independent security/privacy review and remediate findings.
- [ ] Run concurrency, load and abuse-case testing.
- [ ] Complete rollback, restore, incident and support runbooks.

**Exit criteria:** recoverable, monitored staging environment with tested privacy/security controls and named operational ownership.

## Phase 6 — Design acceptance and controlled beta

- [ ] Reconcile all 143 stable Dropbox screen IDs against current routes and actual UI components.
- [ ] Review the full 38-image design asset collection; mark duplicate Board 05, reconcile the asset manifest and flag unapproved labels.
- [ ] Approve the visual system and MVP screen scope; illustrative sample metrics must not be mistaken for production data.
- [ ] Implement only missing/incomplete screens using the accepted design references.
- [ ] Complete responsive, keyboard, accessibility and browser regression acceptance.
- [ ] Approve onboarding, support, beta terms, data handling and feedback process.
- [ ] Obtain explicit beta authorization before inviting users.

**Exit criteria:** design-approved, usable, supported invite-only beta.

## Phase 7 — v1.0 release

- [ ] Freeze scope and publish release criteria.
- [ ] Validate clean install, forward upgrade, backup/restore and rollback.
- [ ] Verify all security, privacy, financial and operational gates.
- [ ] Publish accurate user/admin/operator documentation and release artifacts.
- [ ] Obtain explicit production release authorization.

**Exit criteria:** evidence-backed production release; not merely a merged PR.

## Architecture decisions requiring explicit resolution

- The Dropbox design papers propose LangGraph, Temporal and Next.js; the current repository uses a custom database-backed worker and FastAPI-served HTML/CSS/JavaScript. Do not replace working infrastructure automatically. Compare required behavior, reliability, operating cost and migration risk; document and approve the decision before any replacement.
- Approve a persistent API/worker hosting target, PostgreSQL, secrets, TLS, backups and operational owner before deployment. The repository's Compose stack is not evidence of deployed staging.
- Reconcile the old 20-specialist-role references with the current 12 founding-agent baseline. Use the 12-agent registry as the current implementation baseline unless the founder approves a change.

## Current release limits

No verified staging deployment, controlled beta, live provider call, live Whop sandbox acceptance drill, real-money movement, isolated backup/restore drill, independent security/privacy review, load test or production release is evidenced by the current project documentation. Do not claim these gates are complete until exact evidence is recorded.

## Change-control checklist

For every new feature PR, include:
- Existing implementation reused (file paths/routes/tables).
- Missing behavior being added.
- Migration impact (new unique forward-only number or none).
- Workspace/role/capability and approval impact.
- Tests added and exact-head CI evidence.
- Dropbox design/screen IDs affected.
- Explicit statement that no existing capability was duplicated.
