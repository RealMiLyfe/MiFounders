# Worker liveness and operations telemetry

**Status:** Implemented in migration 0030; container health and owner/admin telemetry are available. This is process liveness, not an execution SLA.

## Runtime behavior

The separate worker writes a heartbeat when it starts, while idle, when it claims a job, after completion/failure, and during graceful shutdown. The heartbeat row stores only the bounded worker ID, status, timestamps, completion/failure counters and last error code. It does not store task payloads or expose the current job ID through the operator API.

- `idle`: process is polling and not currently executing a job.
- `busy`: process has claimed a job.
- `stopped`: process completed its graceful shutdown.
- A killed/unreachable worker retains its last status and timestamp; the health probe marks it unhealthy when the heartbeat is stale.

The Compose worker healthcheck runs `python -m app.worker_healthcheck` against PostgreSQL and requires an idle/busy heartbeat fresher than 60 seconds. The API container is not coupled to worker availability; the worker can be intentionally disabled without making the app readiness endpoint fail.

## Operator API

`GET /api/admin/workers/health?workspace_id=...` requires owner/admin access to the selected workspace. It reports global process telemetry (worker ID, status, start/last-seen times, success/failure counts and last error code), but never exposes job payloads or other workspace data.

## Limits

The current deterministic allowlisted tools are short-running. If future approved tools can run longer than the health threshold, add a bounded heartbeat pulse while the lease is renewed and make the healthcheck threshold configurable. The heartbeat table is operational state, not the tamper-evident job audit chain. It does not replace logs, metrics, alerts, queue-depth monitoring, or incident response.
