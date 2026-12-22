# Staging deployment and worker operations

## Architecture

MiFounders is a FastAPI application plus a separate, opt-in Python worker. Both connect to the same PostgreSQL database. The API serves the UI and authenticated endpoints; the worker polls the durable job queue and executes only independently approved tools from app/agents/tool_registry.json.

Use a container platform that supports long-running services and persistent managed PostgreSQL. The API and worker are separate continuously running processes. Vercel's request/response functions are not the worker runtime for this continuous polling process. Do not deploy the worker as a serverless function or use SQLite for multi-process staging. Choose the host only after confirming private service networking, TLS, persistent secrets, database backups, logs, health checks, and rollback support.

## Local staging stack

The checked-in compose.yaml defines PostgreSQL 17, the API container, and a separate worker container. The API is bound to loopback by default so a TLS reverse proxy can terminate HTTPS in front of it. The database is not published to the host.

1. Copy staging.env.example to an untracked environment file (for example .env.staging). Supply a real transactional SMTP host/sender and credentials when required; do not use the example placeholders.
2. Generate a unique database password and a 48+ character application secret. URL-encode the password in MIFOUNDERS_DATABASE_URL; never commit the filled file. Keep the beta invite allowlist empty until specific testers are approved.
3. Set MIFOUNDERS_PUBLIC_BASE_URL to the exact HTTPS origin that the reverse proxy will serve.
4. Run docker compose --env-file .env.staging -f compose.yaml config and review the rendered configuration locally. Confirm both API and worker receive the invite-only, verified-email, and SMTP settings required by preflight. Do not publish the rendered configuration because it contains secrets.
5. Build and start: docker compose --env-file .env.staging -f compose.yaml up -d --build.
6. Verify /health, /ready, HTTPS cookie attributes, registration/login, workspace isolation, and a controlled approved task workflow. Inspect API and worker logs; they must not contain session tokens, passwords, database URLs, or tool arguments.
7. Verify database backups and restore before loading any real customer information.

The application runs migrations on startup. The worker waits for API readiness, then starts its queue loop. The worker is enabled only in its own container. It can be stopped independently without stopping the API.

## Required staging configuration

- MIFOUNDERS_ENV=staging
- MIFOUNDERS_DATABASE_URL: PostgreSQL DSN with URL-encoded credentials
- MIFOUNDERS_SECRET_KEY: unique random secret, at least 48 characters
- MIFOUNDERS_PUBLIC_BASE_URL: exact HTTPS origin, no path/query/fragment
- MIFOUNDERS_COOKIE_SECURE=true
- Worker only: MIFOUNDERS_WORKER_ENABLED=true and a unique MIFOUNDERS_WORKER_ID

The preflight command fails closed when required settings are missing or insecure:
- API: python -m app.staging_preflight
- Worker: python -m app.staging_preflight --worker

## Operational monitoring

- `GET /health` is a liveness probe; it does not prove database readiness.
- `GET /ready` verifies database connectivity and that all checked-in migrations have been applied.
- `GET /api/admin/workers/health?workspace_id=...` exposes process-level worker heartbeats to workspace owners.
- `GET /api/admin/operations/summary?workspace_id=...` exposes owner-only, workspace-scoped job counts, pending approvals, dead-letter totals, and recent failure metadata. It deliberately omits job payloads and user-provided arguments.
- `GET /api/agent-jobs/{job_id}/verify-audit?workspace_id=...` verifies the hash-linked event chain for an individual job.

Monitor API readiness, worker heartbeat freshness, queue depth, dead-letter growth, failed jobs, and finance reconciliation as separate signals. A healthy API does not imply a healthy worker. Alert on stale worker heartbeat, sustained queue growth, repeated dead-lettering, or audit-chain verification failure. Do not place secrets, raw prompts, tool arguments, or customer data in metrics labels or alert payloads.

## Worker commands

- Run one poll/claim cycle: python -m app.worker --once
- Run continuously: python -m app.worker --poll-seconds 2
- Limit a process to a fixed batch: python -m app.worker --max-jobs 25

Set MIFOUNDERS_WORKER_ENABLED=true only on the worker service. The process handles SIGTERM/SIGINT, logs job IDs/action names and result status, and does not log secrets or raw arguments. Lease duration defaults to 120 seconds and the heartbeat pulse defaults to 20 seconds; configure MIFOUNDERS_WORKER_LEASE_SECONDS and MIFOUNDERS_WORKER_HEARTBEAT_SECONDS (or the equivalent CLI flags). The pulse must be shorter than the lease and no more than one third of its duration. A lost lease prevents the worker from marking the job successful. Compose checks the persisted heartbeat with app.worker_healthcheck.

## What the worker can execute

The current registry contains six approval-bound tools:
1. division.workflow.draft: deterministic draft from the approved division workflow definition; not an LLM call.
2. workspace.task.create: creates one task in the job's workspace after validating division, title, priority, due date and assignee membership.
3. agent.model.generate: bounded analysis through the metered LiteLLM gateway. It has no tools; it requires an enabled catalog model, budgets, prepaid credits and explicit approval. Keep it disabled while paid providers are deferred.
4. workspace.task.list: bounded, workspace-scoped task read.
5. workspace.project.list: bounded, workspace-scoped project read.
6. workspace.sop.list: bounded, workspace-scoped SOP summary read.

Every tool job must be approved by a workspace owner/admin who is not the requester. The worker rechecks the approval, agent status/version, capability grant, action/data scope, tool registry, and argument allowlist before execution. No email, public publishing, CRM outreach, payments, file deletion, permission changes, or third-party APIs are available to the worker.

## Queue, retries, and recovery

- Queue claims are conditional and leased to a configured worker identity.
- Job idempotency keys are workspace scoped and cannot be reused with a different payload, agent, capability, or action.
- Tool writes have a unique execution receipt by job ID, persisted in the same database transaction as the task and audit record. If a worker crashes after the write but before job completion, a later attempt returns the saved receipt rather than creating a duplicate.
- Unexpected worker failures retry with bounded exponential backoff (5, 10, 20, 40, 80, 160, then capped at 300 seconds); after three attempts the job is dead-lettered (status=failed, dead_lettered_at set).
- Expired worker leases are recovered and either rescheduled or dead-lettered. Stale workers cannot complete or fail a job after their lease expires.
- During a long-running bounded tool call, a background pulse renews the lease and worker heartbeat. If renewal fails, the worker refuses successful completion.
- Worker liveness is persisted in migration 0031. Owner/admin GET /api/admin/workers/health?workspace_id=... exposes coarse global process telemetry only; no job payloads or current job identifiers are returned.
- The worker is a single-process poller in this milestone. Increase replicas only after load/concurrency tests and a dedicated least-privilege worker DB role.

## Audit trail

Every job lifecycle transition appends an event with actor, timestamp, event type, and details. New events include a SHA-256 previous-event link and event hash; GET /api/agent-jobs/{job_id}/verify-audit?workspace_id=... checks the chain. Task tool execution also creates the application's workspace audit event and an idempotent execution receipt.

The hash chain is tamper-evident for accidental or partial alteration, not a substitute for an externally immutable/WORM audit archive. A database owner able to rewrite all rows can recompute the chain. Do not describe this as immutable storage.

## Staging exit gates before beta

- Deploy the exact reviewed commit to a dedicated staging environment and verify health/readiness.
- Verify migrations from a clean PostgreSQL database and an upgrade from the prior schema.
- Test owner/admin review, self-approval denial, worker-disabled behavior, approved execution, duplicate delivery, worker crash after tool write, retry/backoff, expired-lease recovery, dead-letter inspection, and audit-chain tampering detection.
- Confirm HTTPS cookies, CSRF origin, password reset/verification mail, proxy headers, secret handling, log redaction, backup/restore, dependency scan, accessibility, browser matrix, and load/concurrency tests.
- Run an independent security review and resolve all critical/high findings.
- Keep model provider integrations and external tools disabled until data terms, consent, budgets, scopes, per-tool approvals, and kill-switch behavior are reviewed.
- Start beta by invitation with a small named cohort, support owner, incident process, feedback channel, and a documented rollback plan. Do not onboard real users until the staging gates are signed off.


## Privacy and data lifecycle

See [PRIVACY_DATA_LIFECYCLE.md](PRIVACY_DATA_LIFECYCLE.md) for the current ephemeral
retention schedule, owner-only cleanup endpoint, and explicit account/workspace
deletion boundaries. The retention runner never deletes financial ledger records,
agent job history, or audit events. Treat workspace exports as sensitive data.


## PostgreSQL backup and restore safeguards

The Compose `pgdata` volume is persistence, not a backup. Before staging contains real founder data, configure encrypted off-host PostgreSQL backups with a documented retention window and, where the hosting tier supports it, point-in-time recovery (WAL archiving). Restrict backup access separately from application access; never commit dumps, credentials, or encryption keys.

Example operator workflow (run from a trusted host with `DATABASE_URL` supplied through the secret manager; do not paste credentials into shell history):

```sh
umask 077
pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" --file="mifounders-$(date -u +%Y%m%dT%H%M%SZ).dump"
pg_restore --list mifounders-YYYYMMDDTHHMMSSZ.dump
```

Restore drills must use an isolated, empty recovery database, not the live staging/production database:

```sh
createdb mifounders_restore_drill
pg_restore --exit-on-error --no-owner --no-acl --dbname=mifounders_restore_drill mifounders-YYYYMMDDTHHMMSSZ.dump
```

After restore, verify migration versions, workspace membership isolation, representative business/task/SOP data, agent-job and audit-event counts, ledger balance/reconciliation invariants, and `/ready`. Record backup timestamp, checksum, encryption/key version, restore duration, validation result, and operator. Define RPO/RTO with the host before beta; the commands above are not a substitute for automated scheduled backups or PITR. Keep at least one encrypted backup outside the primary hosting account and test key recovery. Never run a restore over a live database as a routine test.

## Legal hold operations

Active workspace holds in `workspace_retention_holds` suspend the scheduled and owner-triggered ephemeral cleanup for that workspace. Hold creation/release is currently a restricted database-operator procedure; do not expose direct SQL access to workspace owners or application users. Require documented authority, a matter/reference, an independent reviewer, and a recorded change ticket before inserting or releasing a hold. Never release a hold merely because its end date passed without confirming the preservation obligation is over. The retention job does not delete financial records or audit history, but legal holds should be reviewed against all relevant systems and backup retention too.
