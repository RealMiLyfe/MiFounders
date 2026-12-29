# MiFounders — v0.9.0-dev (unreleased)

MiFounders is a standalone, cloud-first operating system for founders and businesses. It has its own repository, data, identity, APIs, secrets, deployment, and operations. MiLyfe is only a conceptual/brand reference; no MiLyfe runtime or platform dependency is part of this build.

**Release state:** development only. PR #1 (source import) and PR #14 (integrated Wave 1) remain draft/unmerged. The active integration branch is `mifounders/swarm-wave-1`; PR #14 is based on the unmerged import branch. This is not a deployed staging environment, private beta, or production release.

## Current implementation

- FastAPI application with SQLite development/test support and PostgreSQL 17 integration; same-origin session, CSRF/origin protections, workspace authorization, and audit-backed business operations.
- Twelve versioned founding-agent specifications (v1.1.0) and twelve division-specific workflow definitions. Each agent now has a role-scoped capability grant set; task creation is limited to Chief Strategy, Business Architect, Operations, AI Workforce Manager and Automation Engineer, while SOP reads are limited to those roles plus Governance.
- Persistent workspace-scoped agent jobs, independent owner/admin approval, payload-hash binding, idempotency, bounded leases, retries/backoff, expired-lease recovery, dead-letter handling, and hash-linked job audit events.
- Six registered tools: division workflow drafting, task creation, model generation through the metered gateway, and bounded workspace task/project/SOP reads. Tools are allowlisted, argument-validated, capability-checked, workspace-scoped, lease-checked, and approval-bound.
- Metered agent gateway loads the assigned agent's versioned role, mission, instructions, skills, memory/context policy and expected outputs from `app/agents/founding_agents.json`. It validates the agent version before budget reservation or dispatch. Model output still uses one shared summary/recommendations schema.
- Worker process heartbeat and health endpoint, with a bounded background lease-renewal pulse for long-running jobs. Losing the lease prevents successful completion.
- FIN-1 double-entry finance ledger and hash-chained finance audit; FIN-2 authoritative AI cost meter and workspace/platform budget reservations; FIN-3 prepaid credit reservations, source-aware lots, expiry and refund reconciliation; FIN-4 monetization revenue recognition events linked to balanced FIN-1 journal entries.
- Nine stable OpenAI/Anthropic/Google Vertex AI model aliases with effective-dated reference prices. All nine model rows remain disabled and unapproved. Anthropic/Vertex exact model IDs and account eligibility must be rechecked before activation.
- LiteLLM-compatible provider gateway with reserve-before-dispatch, provider-reported usage settlement, prepaid-credit capture/release, provider-expense posting, and job-keyed output receipts. Paid provider execution is deferred and disabled; no provider credentials or paid accounts are required for the current build.
- Whop sandbox billing adapter, verified webhook handling, event deduplication, entitlement/credit processing, refund/dispute controls and payout records. No live sandbox checkout/withdrawal drill or production money movement has been evidenced.
- Docker Compose staging stack for PostgreSQL 17, API and worker, fail-closed staging preflight, invite-only beta controls, Chromium/local-SMTP browser regression, and dependency-audit workflow.

## What is not finished

- No free local/open-weight inference backend is implemented. Deterministic workflow/task tools remain usable; they are not LLM inference.
- Role-scoped per-agent grants and version-matched division-specific output schemas are implemented. Bounded cross-agent delegation now persists parent/child jobs, checks explicit source/target permissions, caps depth/children, gates parent completion on required specialists, and records lifecycle audit events. Autonomous orchestration policy and additional finance/CRM/marketing/people/analytics domain tools remain open.
- The Dropbox architecture decisions identify LangGraph for agent coordination, Temporal for durable execution, and Next.js for the web UI. The current repository does not include LangGraph, Temporal or a Next.js app; it uses a custom database-backed polling worker and static HTML/JavaScript served by FastAPI. This architecture divergence must be consciously resolved before v1.0.
- FIN-4 records owner/admin-entered revenue recognition; it does not serve ads, run marketplace checkout, pay sellers, or distribute venture proceeds. Venture approval references are stored as text and are not contract-verified.
- The imported source archive was reconstructed from text files. The original binary `app/static/official-logo.webp` was not imported; the current UI uses a text-based mark.
- No staging deployment, controlled beta, live provider call, live Whop sandbox drill, backup/restore drill, independent security/privacy review, load test, or production release has occurred.
- MFA/SSO, full account/workspace deletion and retention propagation, operational alerting, support/incident ownership, accessibility sign-off, and rollback/restore rehearsals remain release gates.

## Migration sequence

The integrated branch has a unique forward-only migration sequence through `0034`:

- `0031_agent_worker_heartbeats.sql`
- `0032_monetization_revenue_events.sql`
- `0033_current_provider_catalog_refresh.sql`
- `0034_correct_openai_standard_model_and_price.sql`
- `0035_agent_capability_matrix.sql`

Other open PR stacks reuse migration numbers for different schemas. Do not merge PR #2/#7/#10/#11/#12 into this branch unchanged; reconcile only through forward-only unique migrations.

## Validation

Full GitHub Actions run #49359454404 passed on implementation head `85642c4bc1dfedc9e58cdf7456c7fef1c58be729`:
- SQLite: 143 passed.
- Chromium + local SMTP browser regression: passed.
- PostgreSQL 17: 143 passed.
- Application and worker Docker build: passed.
- Cleanup: passed.

Security run #49359454379 passed the pinned dependency audit and staging-preflight/AI-approval tests. One upstream Starlette/AnyIO deprecation warning and the GitHub Actions Node 20-to-24 transition warning remain. These CI results do not mean staging is deployed or that the independent security/beta gates have passed. Migration 0035 upgrades existing built-in agent instances from spec v1.0.0 to v1.1.0; pending v1.0.0 jobs fail closed at execution and should be resubmitted. Job idempotency is now bound to agent version, capability, action, data scope, requester and payload hash.

## Run locally

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run the worker separately only after configuring PostgreSQL and worker settings:

```powershell
$env:MIFOUNDERS_WORKER_ENABLED="true"
$env:MIFOUNDERS_WORKER_ID="local-worker"
$env:MIFOUNDERS_WORKER_LEASE_SECONDS="120"
$env:MIFOUNDERS_WORKER_HEARTBEAT_SECONDS="20"
python -m app.worker
```

SQLite is for local development/tests, not a supported multi-process worker deployment.

## Staging and release

See `docs/DEPLOYMENT.md`, `docs/WORKER_HEARTBEATS_AND_OPERATIONS.md`, and `docs/PROJECT_AUDIT_2026-12-14.md`. A hosting target is not yet approved. The December 10 Dropbox handoff recommended evaluating Railway for the persistent PostgreSQL/API/worker stack and explicitly said Vercel team access was not authorized. Do not deploy until the founder approves a MiFounders-only target, database, secrets, TLS, backups and operational owner.

## Project scope

All work in this repository is MiFounders only. Do not modify MiLyfe runtime/services or unrelated projects.
