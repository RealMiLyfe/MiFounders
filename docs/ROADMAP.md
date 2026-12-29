# MiLyfe: MiFounders — product roadmap to v1.0

**Roadmap baseline:** 2026-12-10 (America/New_York)
**Current working-tree target:** `0.9.0-dev` (unreleased, not beta-ready). The released v0.2.0 artifacts are unchanged; milestones v0.2–v0.9 have a mix of partial implementation and external validation gates.
**Source of truth:** the current working tree plus [`IMPLEMENTATION_LEDGER.md`](IMPLEMENTATION_LEDGER.md).
**Release caution:** the v0.2 archive/bundle are the earlier `bb8c2d9` snapshot. Email-flow changes and this roadmap are working-tree changes, not a new release. No future dates or completion claims are implied below.

## Product intent and non-negotiable constraints

Build MiFounders as an independent, useful founder operations product, presented as **MiLyfe: MiFounders**. It must not depend on a MiLyfe runtime. Build real, testable product capabilities rather than presenting mockups or architecture as delivered functionality.

- No fabricated revenue, operational metrics, integrations, AI execution, or user success claims.
- Keep high-impact actions under explicit human authorization; an approval record alone does not perform an action.
- Treat tenant isolation, privacy, auditability, recoverability, and clear capability boundaries as product requirements.
- Preserve the released v0.1/v0.2 artifacts. Do not publish source or create a release without the required authorization.
- A version is complete only when its acceptance criteria have implementation evidence, automated tests, deployment/build evidence appropriate to scope, updated documentation, and a known-limitations record.

## Current snapshot — what exists and what does not

### Implemented in the released v0.2 baseline

- FastAPI service and same-origin responsive web shell; SQLite local adapter and PostgreSQL adapter with versioned migrations.
- Password registration/login, opaque server-side sessions, HttpOnly SameSite cookies, CSRF and Origin/Fetch Metadata defenses, login throttling, server-side workspace checks, approval/audit records, business/task/agent records, and a deterministic planning scaffold.
- Twelve division navigation areas and twelve founding agent specifications. Agent records/specifications do not execute models or tools.

### Present in the current, unreleased working tree

- Migrations 0003 and 0004, email verification/password-reset endpoints and account-action page; one-time token digests, expiry/consumption handling, generic reset response, optional verification gate, SMTP configuration checks, and tests.
- The current branch includes migrations through **0027**. GitHub Actions run [#48619170390](https://github.com/RealMiLyfe/MiFounders/actions/runs/48619170390) passed the complete SQLite suite, PostgreSQL 17 integration suite, and application/worker Docker build on implementation commit `6d5a09456b8d6b1536b214796abfa662903d3ee4`. The exact-head follow-up after documentation synchronization is run [#48619441108](https://github.com/RealMiLyfe/MiFounders/actions/runs/48619441108). This replaces the old 58-test local-only evidence below; the old Chromium/local-SMTP run remains historical evidence from the m0011 snapshot only.
- No current browser E2E, SMTP deliverability, live Whop sandbox, real provider call, staging deployment, backup/restore, load test, or independent security review has been completed. Do not treat this working tree as released or production-ready.

### Important product gaps

The current unreleased branch now includes the persisted 12-agent workforce job system, independent approval flow, bounded worker queue/recovery, allowlisted internal tool execution and audit hash chains; LiteLLM metering with nine disabled aliases mapped to verified OpenAI (GPT-6 Luna/Sol/Astra), Anthropic (Claude Haiku 4.5/Sonnet 5/Opus 5), and Google (Gemini 3.5 Flash-Lite/3.8 Flash/4 Carbon) models; versioned reference prices and the scheduled Gemini 3.8 Flash January 2027 price change; hierarchical budget reservation, cached-input settlement and prepaid micro-USD credit reserve/capture/release; Whop sandbox checkout/webhooks, refunds/disputes/entitlements, bank-evidence payout matching and operator-driven source-order allocation into workspace ledgers. GitHub Actions run 48619170390 passed SQLite, PostgreSQL 17 and the application/worker container build on implementation commit 6d5a094. The exact-head documentation follow-up is 48619441108. Still open: live provider and Whop sandbox drills, subscription-included AI allowance issuance, credit lot/expiry and refund-after-spend policy, payout reversal accounting, automated bank-statement ingestion, ads/marketplace/venture financial modules, dedicated staging, independent security/accounting/legal review, complete deletion/retention, and authorized beta operations. These increments do not close the version exit criteria by themselves.

---

# Sequenced delivery plan

The version labels continue the existing project roadmap. They are milestones, not promises of calendar dates. Work can be reprioritized, but security and tenant boundaries must not be deferred to after risky functionality.

## v0.2 — Authentication, workspaces, database, and security foundation
**Status: In progress — core implementation and local SQLite/PostgreSQL evidence exist.**

### Remaining work
1. **Close out email account flows:** configure a controlled SMTP test service; exercise successful and failed delivery, expiry, replay, throttling, generic responses, link behavior, and account support/recovery steps. Verify trusted public URL and HTTPS behavior without exposing tokens in logs, analytics, referrers, or browser history.
2. **Complete automated verification:** execute the new GitHub Actions PostgreSQL job; add browser-level tests for registration, login, verification-required gating, reset, logout, cookie attributes, and errors. Keep separate SQLite and PostgreSQL evidence.
3. **Harden authentication operations:** assess MFA and SSO scope; define session revocation/rotation, email change, account deletion, password policy, enumeration defenses, and abuse/rate-limit handling. Implement only with tests and UX.
4. **Review database behavior:** test migrations from a clean database and from the released v0.2 schema, transaction rollback, permissions, concurrent token consumption/rate-limit updates, and recovery from failed migration. Decide whether/where RLS is warranted and document owner/superuser bypass assumptions.
5. **Deployment proof:** run Docker/Compose when available; verify health checks, non-root runtime, environment-secret handling, secure cookies behind a correctly trusted proxy, PostgreSQL TLS, shutdown behavior, and persistent storage.
6. **Update release evidence:** reconcile README, API/deployment/security docs, validation report, migration list, and artifact checksums. Keep v0.2 milestone open until its exit criteria below are met.

### v0.2 exit criteria
- Clean-install and upgrade migrations pass on SQLite and supported PostgreSQL under the intended least-privilege application role.
- CI runs and passes the supported test matrix; browser coverage verifies the auth/account flows.
- SMTP/link behavior is exercised in a controlled environment, all secrets are out of source control, and the operational limitations are explicit.
- Security review of auth, CSRF/origin checks, cookies/proxy assumptions, account recovery, rate limits, logging, and tenant access is complete with findings tracked.
- Release notes and checksums describe the actual tested artifact. Passing unit tests alone is not milestone completion.

## v0.3 — Core business records and integration foundation
**Status: Partial — business profiles, task due dates/assignment, tenant-scoped contacts/opportunities, basic owner-managed projects, versioned SOP drafts/publish/archive, invitations, ownership transfer/self-leave, approvals, and audit records exist. Broader CRM lifecycle, task activity/dependencies, document access/retention and deeper workflows remain open.**

### Build
- Define and migrate the core business model: venture/business profile, stage, goals, owners, key dates, and workspace relationship.
- [x] Tenant-scoped contacts/opportunities with create/list/update APIs, explicit workspace checks, manual pipeline stages, optional estimated values, audited changes, and owner/admin audited deletion. Contact deletion preserves opportunities unlinked. Meetings/follow-ups, merge/bulk operations, and richer CRM remain open.
- [x] Task priority/status, due date and organization-member assignment are stored/validated; audit trail records updates. Tenant-scoped task notes/comments are audited, included in export, counted in task rows, and viewer-read-only. Task dependencies are cycle-safe and tenant-scoped; status, assignee, priority, and due-before filters are implemented. Browser smoke covers dependency add/remove and status/priority filtering.
- [x] Business profiles store description/objective/owner/target date. Basic projects support owner, due date and status; SOP records keep immutable numbered drafts with explicit publish/archive. These are bounded first increments; Business milestones and project status history are implemented and tested; linked detail views for projects, procedures, businesses, tasks, contacts, opportunities, approvals and plans now exist; access/retention semantics and broader activity views remain open.
- Make approval records actionable as a governed workflow record: requester, reviewer, scope, expiry, evidence, decision, and immutable history. Still no external action until a later explicit execution design.
- [x] Implemented in this working tree: member list, role controls/removal, invitations, verified email-bound acceptance, sender revocation and recipient decline, with authorization tests and audit events.
- [x] Implemented owner-only ownership transfer and self-service member leave, with audit events, transaction-safe promotion/demotion, and automatic session revocation when leaving the final organization. API tests and browser leave flow pass.
- [x] Invitation expiry, concurrent create/accept/revoke races, double revoke and reissue after expiry are covered by API tests, and migration 0012 enforces one pending invitation per organization and email on SQLite. The pre-existing-account journey is covered by API tests; its browser path was not rerun here.
- Define an integration registry/connection abstraction without claiming integrations are connected. Specify credentials storage, OAuth/secrets, scopes, health and disconnect behavior before implementing any provider.
- Add validated, source-attributed metrics only when underlying records exist; visibly distinguish missing data from zero.

### v0.3 exit criteria
End-to-end workflows work through UI and API; foreign-tenant access is denied; user-facing empty/error/loading states are clear; migrations and tests cover permission boundaries; every displayed metric is traceable to real records; no integration is labelled connected unless exercised against a test account.

## v0.4 — AI workforce registry and governance
**Status: Partial — the unreleased tree now has versioned workspace-scoped role specs, an independent review/publish lifecycle, catalog-validated proposed scopes, registry lifecycle controls, and offline policy-boundary evaluations. Runtime identity/grants, model-level evaluations, and execution remain absent.**

### Build
- [x] Implemented in the unreleased tree: versioned editable workspace role specs with draft, independent review, publish, deprecate, and rollback-as-new-draft; author/reviewer/change history and audit events.
- [x] Added a server-validated capability catalog, data-boundary/action validation, and human-review requirements for sensitive proposed actions. Requests are metadata only, not permissions or runtime grants.
- [x] Workforce UI now creates/edits drafts, submits for review, records independent reviews, publishes/deprecates/rolls back, and pauses/resumes/retires registry instances. Publishing a replacement pauses old-version instances. No model/tool execution occurs.
- [x] Offline policy evaluations now cover adversarial role/instruction text, catalog/action/scope escalation attempts, tenant/role boundaries, lifecycle conflicts, and rollback/version history. These validate the no-execution guardrails, not an LLM refusal benchmark.
- [ ] Decide and implement distinct model configuration/provider policy and a runtime-identity/grant service only after independent security review; never infer authorization from role text or requested capabilities.
- [ ] After provider/data-use decisions, establish model-level refusal, prompt-injection, privacy, version-regression, and failure evaluations with reproducible thresholds.

### v0.4 exit criteria
Spec changes are auditable and versioned; authorization is enforced server-side independently of model output; paused/retired roles cannot run; tests prove that a description or prompt cannot expand permissions. No execution claim in the product UI.

## v0.5 — Controlled AI planning and model gateway
**Status: Partial — LiteLLM is the selected gateway with nine disabled model aliases across OpenAI, Anthropic and Google; FIN-2 reserves workspace/platform budgets, protects dispatch idempotency, settles normalized/cached token usage, and posts provider expense. FIN-3 requires prepaid micro-USD credits and reserves/captures/releases them around metered calls. No live provider call or production LiteLLM deployment has been validated; automatic cross-provider task routing/failover and open-weight serving remain later gates.**

### Decide before implementation
- Select model provider(s), data-processing locations/terms, retention and training settings, allowed data classes, budget/quotas, timeouts, and provider failover policy.
- Define a provider-neutral server-side gateway, managed secrets, per-workspace/user authorization, redaction, request IDs, cost/usage limits, and safe error handling. Never expose provider secrets to the browser.
- Define what data may be sent to a model, user notice/consent, retention/deletion, and opt-out behavior. Do not send regulated/sensitive data by default.

### Build incrementally
- [x] Implemented a rule-based planning preview with 15-minute expiry/discard, no workspace-record retrieval, and no task persistence until explicit confirmation. Suggestions are visibly separated from saved tasks.
- [x] Added an optional server-side OpenAI-compatible gateway adapter (disabled by default), per-request consent, objective-only submission, timeout/output schema checks, no tools/redirects, per-user/workspace daily quota, and safe error handling. Automated tests mock the transport; no real provider call has been made.
- [x] Wrote [`AI_MODEL_GATEWAY.md`](AI_MODEL_GATEWAY.md) with environment configuration, data boundary, failure behavior, and the operator decision gate.
- [ ] Select provider and approve its data terms, data classes, notice/consent language, retention, redaction, budgets, and failure/failover policy before enabling the adapter. Current inputs contain only the objective; the gateway reads no records.
- [ ] Add real model-level prompt-injection/refusal, privacy, provider outage/billing, abuse-monitoring, and evaluation gates after the provider decision.
- Do not allow the model to decide its own permissions, approve its own work, or directly issue external side effects.

### v0.5 exit criteria
Provider calls are observable and budget-limited; data use is documented and authorized; offline/failure cases are safe; evaluation suite passes for supported use cases; suggestions are visibly distinct from saved records and executed actions. **Partial evidence:** planning preview/commit and disabled-by-default gateway controls are covered by API/mocked-transport and Chromium tests. Provider selection/terms, real request verification, cost monitoring, privacy policy, and provider-specific model evaluations remain open; v0.5 is not complete.

## v0.6 — Durable workflow and safe execution foundation
**Status: Partial — persisted workspace-scoped agent jobs, approval-bound payload hashes, separate worker process, lease-based claims, expired-lease recovery, bounded retries/backoff, dead-letter handling, allowlisted deterministic internal tools, idempotent task receipts and hash-chained job audit are implemented. Only internal workflow draft/task creation is executable; external APIs, LLM tool calls, email, CRM outreach, publishing and financial actions remain disabled. Staging and operational acceptance are outstanding.**

### Design and build
- [x] Wrote [`WORKFLOW_REQUIREMENTS.md`](WORKFLOW_REQUIREMENTS.md) with operational unknowns, required semantics, comparison criteria, and verification gate. Workload/SLO/deployment inputs are still unknown, so technology selection remains blocked; do not treat Temporal or another candidate as already selected.
- [x] First safe increment: confirmed plans create durable `planned` workflow records, idempotent on the preview key, with a canonical payload SHA-256 and auditable history; duplicate commit returns the original result without duplicate tasks.
- [x] Plan cancellation is owner/admin-only and cancels only an unstarted record; it does not erase saved tasks or execute anything. Sensitive planning review is separate from the requester, expires after 24 hours, binds the workflow payload hash, and cannot be approved if expired, cancelled, or hash-mismatched.
- [x] Documented workflow semantics, operational unknowns, technology comparison criteria, and verification gates in [`WORKFLOW_REQUIREMENTS.md`](WORKFLOW_REQUIREMENTS.md).
- [ ] Collect workload/SLO/deployment inputs and then select a queue/workflow technology; current relational plan ledger is not a worker/queue choice.
- [ ] Implement actual durable dispatch, bounded retries/backoff, timeout enforcement, cancellation during execution, deduplication/recovery/dead-letter handling, scoped grants/revocation, and re-approval on changed action payloads before any side effects.
- Start with reversible, low-risk actions in sandbox/test providers. Add allowlists, rate limits, per-action caps, kill switch, dry-run, and emergency stop.
- Provide operator controls to pause a workflow, revoke a credential, inspect/repair a run, and explain partial completion. Keep execution state distinct from planned/suggested work.

### v0.6 exit criteria
Failure/retry/cancel/replay tests prove no duplicate side effects; approvals bind to an exact action payload and expire; all side effects have actor, authorization, input/output reference, result, and timestamp; users can stop execution; high-impact categories remain blocked absent explicit policy and approval. **Partial evidence:** idempotent plan replay, payload-bound expiry review, and cancellation are tested, but there is no dispatcher or side effect. Retry, timeout, dead-letter, execution revocation, and operator recovery gates remain open.

## v0.7 — Complete integrated product interface
**Status: Partial — responsive shell, search/navigation, Founder HQ, planning, governance/workforce, workflow history, and a functional manual Sales & Growth contacts/opportunities view exist. Many divisions still show capability-boundary/empty states rather than complete business workflows; accessibility/mobile matrix remains unverified.**

### Build
- Turn each division into a usable set of screens and workflows based on v0.3–v0.6 capabilities, not placeholder copy: Founder HQ, Venture Studio, Business Builder, Finance, Marketing, Sales, Operations, People, AI Workforce, Automation, Governance, and Analytics.
- [x] Implemented first working sales workflow: tenant-scoped contact capture and manual pipeline opportunities with stage update, linked contact validation, optional estimates, and empty states. Task create supports due dates/assignees; workspace data export is available from Governance.
- [x] Global workspace search spans tasks, businesses, contacts, opportunities, projects, SOPs, approvals and saved workflow plans, with cross-record navigation. Task status/assignee/priority/due-before filters are implemented. Linked detail dialogs, task/project edit modals and contact-to-opportunity links are implemented.
- [x] Linked detail views, task/project edit modals, role-correct edit buttons and contact/opportunity links are implemented. Remaining: richer filters, consistent permission-denied states for every action, and links from approvals and plans to their source records.
- [x] Six-step onboarding panel, workspace rename/create and capability notes exist. Remaining: help content and clearer AI/execution status indicators.
- Meet keyboard navigation, contrast, responsive layout, screen-reader labels, reduced motion, and accessibility test expectations. Avoid implying financial or operational data exists when it does not.

### v0.7 exit criteria
Representative founders can complete supported tasks end-to-end on desktop and mobile; accessibility and browser tests pass; all controls map to working backend behavior; there are no fake records/metrics or misleading agent/automation claims.

## v0.8 — Production hardening and operations
**Status: Partial foundations only — session inventory/rotation/revoke-others, workspace JSON export, DB/migration readiness probe, CSP/security headers, least-privilege PostgreSQL CI, SQLite/PostgreSQL 17 test matrix, and application/worker Docker build are present. No dedicated staging deployment, backup/restore drill, load test, external provider validation, or independent security review exists.**

- [x] Added browser-cookie session inventory, explicit current-session rotation, and revoke-other-sessions endpoints/controls; API tests cover lifecycle semantics.
- [x] Added membership-scoped workspace JSON export with records/audit history and no credential/session/token hashes; API test verifies tenant scoping and excludes secret material.
- [ ] Production architecture and threat model; tenant-isolation strategy, authorization review, RLS decision, secrets/KMS, encryption-at-rest/in-transit, key rotation, data classification, privacy and retention rules.
- Repeatable build/deploy/rollback, schema migration strategy, environment separation, least-privilege identities, dependency and license scanning, SBOM, container/image scanning, patch cadence.
- PostgreSQL connection pooling, resource limits, query/index review, backups/PITR, tested restore, data export/deletion, disaster recovery and recovery-time objectives.
- Redacted structured logs, metrics, traces, alerting, uptime and queue health, audit-log retention, incident response, security contact, vulnerability response, support/on-call playbooks.
- Browser, API, integration, migration, race/concurrency, load, resilience, accessibility, and security testing. Independent penetration/security assessment and remediation.
- Verify proxy/header trust, TLS, cookie attributes, CSP, CORS policy, rate limits, email abuse controls, upload scanning (if uploads are added), and safe error responses.

### v0.8 exit criteria
Operations can deploy, monitor, rollback, restore, and respond to an incident using documented drills; no critical/high security findings remain open; performance and recovery targets are tested rather than assumed.

## v0.9 — Controlled private beta readiness
**Status: Readiness plan documented; beta operations NOT started / NO-GO.** The runbook is [`PRIVATE_BETA_RUNBOOK.md`](PRIVATE_BETA_RUNBOOK.md); no cohort, staging deployment, support owner, reviewed beta terms, or production endpoint is available/authorized.

- [x] Documented an internal go/no-go runbook, required gates, safe cohort operations, and current evidence/limitations.
- [ ] Recruit a small, explicitly authorized test cohort; define onboarding, support ownership, feedback process, feature flags, beta terms/privacy notice, data-use disclosures, and incident contact.
- Use real accounts only with documented consent and minimal data; provide data export/deletion and account recovery. No fabricated beta activity or success metrics.
- Run a monitored limited deployment, assess support/security signals, review access and audit logs, exercise rollback and incident response, track bugs and usability blockers.
- Decide go/no-go from evidence, not a calendar target. Keep high-risk integrations/actions disabled until separately validated and approved.

### v0.9 exit criteria
Beta participants can understand limitations and manage their data; support/incident/rollback paths are staffed and exercised; critical workflow issues and high-risk security issues are resolved; limitations and known issues are published.

## v1.0 — Public release candidate
**Status: Not started.**

- Freeze scope and dependencies; complete release-candidate testing on the exact tagged artifact; verify migrations from supported prior versions and clean installs.
- Publish install/upgrade/rollback, security, privacy, support, data export/deletion, capability, and known-limitations documentation.
- Verify licenses/attributions, supply-chain evidence, checksums/signatures where applicable, release provenance, and artifact reproducibility.
- Obtain explicit release authorization before publishing source or binaries. Confirm operational coverage, backup/restore, incident response, and service ownership.
- Call it v1.0 only when the agreed product scope is truly implemented and supported. Otherwise ship a clearly labelled preview and keep v1.0 open.

---

# Backlog by product area

| Area | Current state | Remaining work (ordered broadly by dependency) |
|---|---|---|
| Identity & account security | Password auth, sessions, CSRF, login limit; email flows in unreleased tree | Validate mail and browser flows; MFA/SSO decision; email change; recovery; session lifecycle; invite/member UX; abuse controls |
| Organizations & tenancy | Organization/workspace records, server-side checks, basic member roster, role change/removal controls, invitation races handled by a partial unique index | Invitation create/acceptance, ownership transfer, self-service leave, tenant export and workspace rename are implemented; PostgreSQL validation of 0012, deeper tenant tests, RLS/defense-in-depth decision, and tenant deletion remain open |
| Business operations | Business/task records and planning scaffold | Real founder workflows, richer tasks/projects, customers/contacts/opportunities, SOPs/docs, ownership, activity and lifecycle |
| Finance | FIN-1/FIN-2 double-entry ledger and metering; Whop sandbox checkout/webhook adapter; financial dashboard API/UI; payout exception tracking | Live sandbox acceptance, credit consumption, partial refunds, payout-to-workspace allocation, fees/tax, bank-feed evidence, close controls, accountant/legal review |
| Marketing & sales | Navigation areas only; no connected channels or CRM | Campaign/content/pipeline records, review workflow, CRM/channel integrations only after permission/security design; no publish/send claims until verified |
| People & legal | Basic navigation and generic approvals | Team/member lifecycle, roles, onboarding, policy/contract records as appropriate, privacy boundaries; no legal advice/compliance certification claims |
| AI workforce | Founding templates, versioned workspace specs/review/publish, reviewed capability catalog, registry lifecycle records | Evaluations, explicit runtime identities and grants, model gateway/provider policy, then carefully scoped execution only after governance gates |
| Automation | Planning/approval records; no durable execution | Workflow design, run state, retries, cancellation, idempotency, approval binding, recovery, sandbox integrations, kill switch |
| Analytics | Record counts only; no connected performance data | Definitions, provenance, freshness, permissions, validated calculations, missing-vs-zero display, export; never invent metrics |
| Integrations | None live | Registry, secure OAuth/secret management, scopes, disconnect/revoke, test environment, provider-specific validation and health status |
| UI & accessibility | Responsive shell and navigation | Complete CRUD/detail flows, mobile/accessibility, browser automation, onboarding, usable errors, design consistency |
| Platform & operations | Local SQLite and locally tested PostgreSQL adapter; no deployment | CI execution, Compose/cloud deployment, secrets, TLS, monitoring, backups/restore, incident response, scaling and support |

## Recommended next sequence (no dates implied)

1. Continue repository-only v0.3/v0.7 gaps: richer project/SOP detail and access/retention semantics, onboarding/workspace UX, linked detail/edit views, consistent empty/error states, supported division workflows, invitation edge coverage, and accessibility checks. Business milestones/history, task lifecycle/dependencies/filters, project status history, task comments and cross-record search are already implemented locally.
2. Close local v0.8 foundations: data deletion/retention policy and mechanisms, export verification, session UI and operational instrumentation; then run the gated PostgreSQL/CI/Compose/staging checks when those environments are available.
3. Conduct independent auth/tenant/security/privacy review before any real or sensitive user data; resolve findings and decide RLS/deployment assumptions.
4. Keep the optional model provider disabled until terms, data policy, notice/consent, budgets and provider-specific evaluations are approved.
5. Close the v0.9 private-beta runbook gates, obtain explicit authorization and named support/incident ownership, and only then consider a limited cohort. Without these prerequisites the beta remains NO-GO.

## Definition of done for every feature

- User story, scope, permissions, data lifecycle, and failure/abuse cases are documented.
- Backend and UI behavior work together; API validation and authorization are server-side.
- Tests cover success, invalid input, permission denial, tenant isolation, failure/retry as relevant, and migration impact.
- Data is genuine and traceable; no illustrative/mock content is presented as operational fact.
- Accessibility, privacy, security, observability, and recovery implications are reviewed.
- Documentation, completion ledger, known limitations, and release status match what was actually tested.

---

## December 9 implementation update — worker queue and bounded tools

The latest feature branch supersedes earlier roadmap statements that no queue worker or tool execution exists. MiFounders now has a separate opt-in worker, PostgreSQL retry/recovery metadata, bounded leases, dead-letter marking, idempotent execution receipts, and a per-job hash-linked event trail.

Only two internal actions can execute after independent owner/admin approval: deterministic division workflow draft preparation and creation of a task in the same workspace. This is not an LLM runtime or a general external-tool gateway. No outbound communication, payments, publishing, third-party APIs, or permission changes are enabled.

The checked-in Compose stack and staging preflight prepare a PostgreSQL/API/worker deployment, but they are not proof that staging is deployed. Staging still requires a dedicated MiFounders database and container host, HTTPS/proxy and secret configuration, migration/backup/restore verification, account email tests, browser/load tests, independent security review, and an approved support/incident plan. Beta remains NO-GO until those gates pass.

See [WORKER_QUEUE_AND_CONTROLLED_BETA.md](WORKER_QUEUE_AND_CONTROLLED_BETA.md) and [DEPLOYMENT.md](DEPLOYMENT.md).


## December 10 implementation update — metered gateway, Whop sandbox billing, and Financial Command

The branch now connects the planning provider adapter to the existing MiFounders meter and ledger: budget reservation occurs before LiteLLM dispatch, provider usage is settled against the exact price version, and provider expense is posted to the double-entry GL in USD cents while exact micro-USD remains in the usage subsidiary meter. Uncertain calls remain held for reconciliation. Provider catalog models remain disabled pending deployment and live validation.

Whop sandbox billing now has server-created idempotent checkouts, official SDK signature verification, a deduplicated webhook inbox, confirmed payment receipts, recurring subscription payment records, membership entitlement synchronization, full successful refund reversals, dispute holds, and payout event tracking with operator bank-match reconciliation. Partial refunds, payout allocation across workspaces, processor fees, and credit consumption remain gated. Production checkout is hard-locked.

Financial Command displays actual recorded receipts/refunds, metered AI expenses, budgets, costs by agent/venture, subscriptions, credit balances, and reconciliation exceptions. Its contribution figure is a management estimate, not GAAP profit.

The Whop adapter and gateway are covered by repository tests, but there has not yet been a live sandbox checkout/webhook drill or live provider request. Sandbox credentials, Whop account/variant IDs, public HTTPS staging URL, private LiteLLM deployment, and provider keys still need to be configured in the staging secret manager. The branch's latest CI result is the authority for the current test count; staging and beta remain NO-GO until those external checks and the security/accounting review pass.

See [LITELLM_METERED_GATEWAY.md](LITELLM_METERED_GATEWAY.md), [WHOP_SANDBOX_BILLING.md](WHOP_SANDBOX_BILLING.md), [TOKEN_EFFICIENCY_AND_OPEN_WEIGHTS.md](TOKEN_EFFICIENCY_AND_OPEN_WEIGHTS.md), and [DEPLOYMENT.md](DEPLOYMENT.md).


## 2026-12-14 continuation — integration work in progress

The whole-project audit is documented in [PROJECT_AUDIT_2026-12-14.md](PROJECT_AUDIT_2026-12-14.md). The integrated `swarm-wave-1` line now includes worker heartbeat/lease pulse and FIN-4 revenue recognition as forward-only migrations 0031 and 0032. These additions are implemented but require exact-head SQLite, PostgreSQL 17, browser, Docker and security validation before they can be considered complete. Paid model providers remain disabled; deterministic workflow tools are the no-paid-inference baseline. Staging and controlled beta remain NO-GO.


The 2026-12-14 integration wave now adds forward-only migrations 0031–0034 for worker liveness, FIN-4 revenue recognition and the corrected disabled model catalog. The metered agent gateway now uses versioned agent-specific system instructions. These are implementation commits pending exact-head CI; no provider activation, deployment or beta release has occurred.

The agent-specific prompt foundation is in place, but the full swarm is not finished: per-agent capability matrices, division-specific tools, cross-agent delegation/coordination, and a no-paid local/open-weight runtime remain future build work. All paid providers remain disabled.
