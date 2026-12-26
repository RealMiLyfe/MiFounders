# Automation Engine — governed workflow design and preview

## Scope in this wave
This increment adds workspace-scoped, versioned workflow definitions; trigger, condition and proposed-action configuration; independent review; sample-event simulation; and durable preview history.

## Workflow definition
- Trigger types: manual, supported event, or schedule interval.
- Supported events: task created, task status changed, opportunity stage changed, and project status changed.
- Schedule choices: hourly, daily, weekly.
- Conditions: bounded all-match rules using approved workspace event fields and equals / not-equals / contains operators.
- Proposed actions: create task draft, request internal approval, draft a message, or record an audit note.
- Every definition carries a SHA-256 spec hash and immutable version number.

## Review and authorization
- Only workspace owners/admins can create definitions, create versions, submit for review, or review.
- A different owner/admin must review a submitted version; requesters cannot self-approve.
- Review is tied to the current immutable version and its spec hash.
- A new version cannot be created while the current version is in review.
- Approval means the workflow design passed internal review. It does not activate a workflow or authorize an action.

## Preview and run history
- A preview evaluates only the supplied sample event (maximum 8 KB) against the saved conditions.
- A preview stores a durable run receipt, match result, proposed action plan and payload hash.
- Preview history is workspace scoped and included in workspace export.
- Sample event content should not contain passwords, tokens, payment data, or unnecessary personal information.

## Explicitly not enabled
- No event listeners or trigger subscriptions are registered.
- No scheduler is started.
- No worker claims automation runs.
- No task, approval, message, notification, email, CRM update or external action is executed by the preview.
- No integrations, paid models, Arena AI, or external services are called.
- Retry, recovery and dead-letter handling for live automation executions are future work; the existing AI job queue is not silently repurposed.

## API
- `GET /api/automations?workspace_id=...`
- `POST /api/automations`
- `POST /api/automations/{workflow_id}/versions`
- `POST /api/automations/{workflow_id}/submit`
- `POST /api/automations/{workflow_id}/review`
- `POST /api/automations/{workflow_id}/preview`
- `GET /api/automations/runs?workspace_id=...`
- `POST /api/automations/runs/{run_id}/cancel`

## Acceptance
Validate migration 0046 on SQLite and PostgreSQL, workspace isolation, role enforcement, version lock, independent review, spec hash, sample condition matching, preview-only action plan, export coverage, browser workflow and Docker/staging contract.
