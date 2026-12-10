# MiFounders AI Workforce Runtime v1

**Status:** Implemented development foundation; automated SQLite/PostgreSQL coverage and container build are required on each release candidate. Staging is not deployed.
**Scope:** MiFounders only.

## Runtime delivered

- Twelve founding-agent specifications and twelve division workflow definitions are registered independently from the product UI.
- Persisted, workspace-scoped job lifecycle with request idempotency, canonical payload hashes, approval state, bounded structured results, and sequenced audit events.
- Explicit per-agent capability grants, capability catalog checks, scope/action allowlists, and human approval for review-required actions.
- The requester cannot approve their own request. Approval binds to the exact job payload hash.
- Separate worker process/container claims jobs using conditional updates and bounded leases. Only the worker holding the current lease can complete or fail a job.
- Expired leases are recovered; retryable failures use bounded exponential backoff (three attempts by default); exhausted jobs are marked failed/dead-lettered.
- Tool execution is explicit and centrally allowlisted. The worker rechecks approval, agent state/version, grants, capability catalog, tool/action mapping, data scope, argument allowlist, and lease before execution.
- Executable tools are currently limited to deterministic division-workflow draft preparation and same-workspace task creation. Task write, audit event and unique execution receipt commit together to prevent duplicate task writes after a worker crash.
- Per-job audit events are hash chained and verifiable through an authenticated workspace-scoped endpoint.
- Docker Compose defines PostgreSQL 17, the FastAPI application and a separate worker. CI runs SQLite and PostgreSQL 17 suites and builds the application/worker image.

## Lifecycle

`awaiting_approval -> queued -> running -> succeeded | failed`

Rejected requests become `cancelled`. Jobs not requiring human review may enter `queued` directly. A worker lease is required for completion/failure. Retries are bounded and delayed; expired leases are recovered without duplicating committed tool receipts.

## API and operator entry points

- `POST /api/agent-tools/jobs` — create an approval-gated internal tool proposal.
- `POST /api/agent-jobs/{job_id}/review` — independent owner/admin review.
- `GET /api/agent-jobs?workspace_id=...` — inspect queue, retries and failed/dead-lettered records.
- `GET /api/agent-jobs/{job_id}/events?workspace_id=...` — inspect lifecycle events.
- `GET /api/agent-jobs/{job_id}/verify-audit?workspace_id=...` — verify the event hash chain.
- `python -m app.worker --once` — run one queue poll.
- `python -m app.worker --poll-seconds 2` — continuous polling loop.

## Security boundary and exclusions

This is a bounded internal execution runtime, not an unrestricted autonomous agent. It does not enable arbitrary Python/shell execution, filesystem access, external HTTP tools, email sending, CRM outreach, public publishing, payment or financial transactions, access-control changes, or third-party integrations. Division draft tools are deterministic templates, not LLM-generated content. The worker is not enabled inside the API process.

Model calls remain separate from the workforce queue. The optional LiteLLM planning gateway is disabled unless a private endpoint, scoped virtual key, enabled model/price version, active workspace/platform budgets, and prepaid user credit balance are all configured. FIN-2 remains authoritative for provider cost; FIN-3 reserves/captures micro-USD credits. No agent can access provider keys or bypass the meter/ledger.

## Remaining staging work

- Provision a dedicated MiFounders PostgreSQL database and container host. Do not reuse unrelated projects or production data.
- Configure application, worker, database and LiteLLM secrets through the host secret manager. Configure TLS, trusted public origin, secure cookies, database network restrictions, backups and restore.
- Deploy the exact reviewed commit; verify `/health` and `/ready`; run the full API/account/worker smoke suite.
- Exercise all 12 division workflow drafts, approval/rejection, replay after simulated worker crash, lease expiry, retries, dead-letter handling, audit-chain verification and workspace isolation on staging.
- Run browser/accessibility and load/concurrency tests, SMTP verification/reset tests, dependency/security scans and independent security review.
- Establish beta operations: named support owner, incident escalation, feedback route, backup/restore schedule, rollback steps, cohort invitations, data handling notice and worker kill switch.

## Release decision

**Not beta-ready.** Implementation and CI validation are progressing, but staging, real-provider validation, production operations, specialist security review and beta support/terms are not complete. Keep external integrations and provider calls disabled until the relevant release gates pass.
