# Worker queue and controlled beta milestone

## Implemented in this milestone

- PostgreSQL migrations 0014 and 0015 add bounded retry metadata, delayed availability, dead-letter timestamps, idempotent tool receipts, and sequenced per-job audit hash fields.
- Background worker process polls only jobs with an independent approval decision. It runs as a separate opt-in process/container and handles graceful termination.
- Queue claims use conditional updates and bounded leases. Expired leases are rescheduled; exhausted attempts become failed/dead-lettered records.
- Retryable worker failures use exponential backoff starting at five seconds and capped at five minutes, with three total attempts by default.
- Tool registry is explicit and centrally allowlisted. The worker rechecks job approval, assigned agent state/version, agent capability grants, capability catalog, tool/action mapping, data scope, argument allowlist, and the current worker lease.
- Executable tools are limited to deterministic division workflow draft preparation and same-workspace task creation. The task write, audit row, and unique execution receipt are committed together, so a crash before job completion does not duplicate the task on retry.
- New job events are linked by a per-job SHA-256 hash chain and deterministic event sequence. An authenticated verification endpoint detects inconsistent event history.
- Docker Compose now runs PostgreSQL 17, the FastAPI application, and a separate worker. Staging preflight requires PostgreSQL, HTTPS public origin, secure cookies, and a unique application secret. Migration 0030 records worker heartbeats/counters; Compose healthchecks the worker against PostgreSQL, and owners/admins can inspect process telemetry without seeing job payloads.
- CI tests the SQLite/PostgreSQL 17 matrix and builds the application/worker image.

## API and operator entry points

- POST /api/agent-tools/jobs — create an approval-gated internal tool proposal.
- POST /api/agent-jobs/{job_id}/review — independent owner/admin review.
- GET /api/agent-jobs?workspace_id=... — inspect queue, retries, and failed/dead-lettered records.
- GET /api/agent-jobs/{job_id}/events?workspace_id=... — inspect lifecycle events.
- GET /api/agent-jobs/{job_id}/verify-audit?workspace_id=... — verify the event hash chain.
- GET /api/admin/workers/health?workspace_id=... — owner/admin process liveness and coarse success/failure counters.
- `python -m app.worker_healthcheck --worker-id ...` — container health probe.
- python -m app.worker --once — run one queue poll.
- python -m app.worker --poll-seconds 2 — continuous polling loop.

## Explicit exclusions

No model provider calls, arbitrary shell or filesystem access, external HTTP tools, email sending, CRM outreach, public publishing, payment or financial transactions, access-control changes, or third-party integrations are enabled. Division drafts are deterministic templates, not model-generated content. The worker is not enabled in the API container.

## Remaining staging work

- Complete Vercel team access approval if using the existing Vercel account to inspect the app/project. Vercel is not the continuous worker runtime; staging needs a container host for the worker and PostgreSQL.
- Identify and provision a dedicated MiFounders staging PostgreSQL database and container host. Do not reuse the unrelated Supabase project named operation-rebuild.
- Configure secrets through the host's secret manager, never a committed file. Configure TLS termination, public base URL, secure cookies, database network restrictions, backups, and restore.
- Deploy the exact reviewed commit; verify /health and /ready and run the full API/account/worker smoke suite.
- Verify PostgreSQL clean install and upgrade migration paths, including 0014/0015, on the staging database.
- Exercise approved task creation, all 12 workflow draft jobs, replay after simulated worker crash, lease expiry, retries, dead-letter handling, audit-chain verification, and workspace isolation.
- Run browser/accessibility and load/concurrency tests, SMTP verification/reset flow tests, dependency/security scans, and an independent security review.
- Establish beta operations: named support owner, incident escalation, feedback route, backups/restore schedule, rollback steps, cohort invitations, data handling notice, and a kill switch for worker execution.

## Beta decision

Current state: implementation and CI validation in progress; staging not yet deployed. Do not invite real users or load real customer data until staging, security, backup/restore, account email, and operational sign-off gates are completed. Keep model and external integrations disabled.
\n\nSee `WORKER_HEARTBEATS_AND_OPERATIONS.md` for liveness semantics and the distinction between operational heartbeat state and the tamper-evident job audit chain.\n