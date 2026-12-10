# Worker liveness and operations telemetry

**Status:** Implemented in migration 0030; container health and owner/admin telemetry are available. This is process liveness, not an execution SLA.

## Runtime behavior

The separate worker writes a heartbeat when it starts, while idle, when it claims a job, during long-running work, after completion/failure, and during graceful shutdown. While a tool is executing, a bounded background pulse renews the database lease and refreshes the process heartbeat every 20 seconds by default. The lease defaults to 120 seconds; the pulse interval must be at most one third of the lease and no more than 60 seconds. Lease renewal is conditional on the existing worker identity and an unexpired lease. If renewal fails, the worker marks the lease as lost and will not mark that job successful. The heartbeat row stores only the bounded worker ID, status, timestamps, completion/failure counters and last error code. It does not store task payloads or expose the current job ID through the operator API.

- `idle`: process is polling and not currently executing a job.
- `busy`: process has claimed a job.
- `stopped`: process completed its graceful shutdown.
- A killed/unreachable worker retains its last status and timestamp; the health probe marks it unhealthy when the heartbeat is stale.

The Compose worker healthcheck runs `python -m app.worker_healthcheck` against PostgreSQL and requires an idle/busy heartbeat fresher than 60 seconds. The worker accepts `MIFOUNDERS_WORKER_LEASE_SECONDS` and `MIFOUNDERS_WORKER_HEARTBEAT_SECONDS` (or the equivalent CLI flags); invalid or unsafe intervals fail startup. The API container is not coupled to worker availability; the worker can be intentionally disabled without making the app readiness endpoint fail.

## Operator API

`GET /api/admin/workers/health?workspace_id=...` requires owner/admin access to the selected workspace. It reports global process telemetry (worker ID, status, start/last-seen times, success/failure counts and last error code), but never exposes job payloads or other workspace data.

## Limits

The current tools remain deterministic and allowlisted. The lease pulse supports longer bounded executions but does not make arbitrary or unbounded tools safe: every tool still needs a timeout/cancellation policy, idempotency, and explicit capability review. A worker that loses its lease must not commit job completion; tool side effects must remain idempotent because a retry may be scheduled after lease expiry. The heartbeat table is operational state, not the tamper-evident job audit chain. It does not replace logs, metrics, alerts, queue-depth monitoring, or incident response.
