# AI Workforce Runtime v1

## What this increment adds

- A deterministic job lifecycle for the founding-agent workforce.
- Capability checks against the capability catalog and explicit per-agent grants.
- Scope and action allowlists; no wildcard or implicit privilege expansion.
- Human approval for actions marked as review-required in the catalog.
- A separate human reviewer is required; the requesting user cannot approve their own request.
- Payload hashes are recorded with the job and approval.
- Worker claims are lease-bound; only the worker holding the lease may complete or fail the job.
- Results and errors are bounded and stored as structured objects/codes.

## Lifecycle

`awaiting_approval -> queued -> running -> succeeded | failed`

An action not marked for human review enters `queued` directly. Rejected requests become `cancelled`.

## Security boundary

This is the first runtime primitive, not a production worker service. It does not:
- call an LLM or execute arbitrary Python/shell;
- access external APIs, email, CRM, payment rails, or user secrets;
- dispatch tasks from the existing workflow planner;
- persist jobs to the application database;
- recover expired leases or run retries.

The next implementation step is to persist this state machine in a new migration and expose authenticated, workspace-scoped endpoints. A separate adapter registry and worker process must be added before any real tool execution. Existing agent prose specs remain descriptive and do not grant access; only explicit runtime grants should authorize capabilities.
