# Automation Engine — governed workflow builder

## What this release adds
- Workspace-scoped, versioned workflow definitions with immutable published versions.
- Manual, allowlisted internal audit-event, and bounded UTC interval-schedule trigger contracts.
- Declarative input conditions with a small comparison-operator allowlist.
- Reviewed internal action descriptors: draft a task, draft an agent job, or request human approval.
- A run ledger containing the exact workflow-version snapshot, inputs, SHA-256 integrity digest, condition result, idempotency key and lifecycle status.
- Independent owner/admin approval or rejection of a matching run; requester self-approval is denied.
- Cancellation of pending approval requests, workspace isolation and audit events.

## Safety boundaries
- Event triggers use the existing audit stream and a durable, recoverable outbox; schedule triggers use the existing opt-in worker and atomic due-time claims.
- Arbitrary code, shell commands, URLs, external APIs, emails, publishing, payments, model dispatch and unrestricted tool calls are not accepted as actions.
- The action catalog stores an intended plan; it does not execute the described actions.
- Every matching run requires an independent review. Approval records authorization of the exact immutable snapshot only; status is `approved_not_executed`.
- Conditions that do not match produce `skipped_condition` and do not create an approval request.
- The existing opt-in MiFounders worker handles event/schedule orchestration; no competing worker is introduced. Automation action execution remains disabled.
- Existing AI Workforce approval, capability checks, idempotency and worker controls remain unchanged.

## API surface
- `GET /api/automation/workflows?workspace_id=...`
- `POST /api/automation/workflows`
- `PATCH /api/automation/workflows/{workflow_id}` (current draft only)
- `POST /api/automation/workflows/{workflow_id}/versions`
- `GET /api/automation/workflows/{workflow_id}/versions?workspace_id=...`
- `POST /api/automation/workflows/{workflow_id}/publish?workspace_id=...`
- `POST /api/automation/workflows/{workflow_id}/runs`
- `GET /api/automation/runs?workspace_id=...`
- `POST /api/automation/runs/{run_id}/review`
- `POST /api/automation/runs/{run_id}/cancel`
- `GET /api/automation/events?workspace_id=...` (workspace-scoped outbox status)
- `POST /api/automation/events/{outbox_id}/retry` (owner/admin dead-letter requeue)

## Next release boundary
A subsequent implementation may add separately allowlisted internal action execution adapters, idempotent action receipts, and execution-result recovery. Each adapter must be separately reviewed and tested. This release intentionally creates approval records only and does not execute actions.
