# Persistent AI Workforce Jobs — v1

Adds migration-backed job persistence and a workspace-scoped service layer. This does not start workers or execute model/tool calls.

## Data model
- `agent_jobs`: workspace, agent/version, capability/action/scope, requester, canonical payload and SHA-256, state, approval, lease, attempts, result/error, idempotency key, timestamps.
- `agent_job_events`: append-only lifecycle events.
- Indexes support workspace/status queues, expired-lease scans, and per-workspace idempotency.

## Controls
- Requester must be a member of the target workspace.
- Approval requires an owner/admin distinct from the requester.
- Approval is bound to the original payload hash.
- Claims use a conditional database update so concurrent workers cannot both claim the same live job.
- Expired leases can be reclaimed; attempts increment.
- Completion/failure requires the current worker and an unexpired lease.
- Lifecycle changes and events commit together; reads are workspace-filtered.

## Deliberate limits
No authenticated HTTP routes, worker daemon, scheduler, model provider, external tool adapter, or side-effect execution is included. Worker IDs are trusted service identities at this layer; a future worker gateway must authenticate them before exposing claims over a network.
