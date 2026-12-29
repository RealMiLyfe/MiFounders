# Automation Engine — Versioned Workflow Builder

## Purpose
Create versioned, workspace-scoped workflow definitions with narrow trigger types, allowlisted conditions and reviewed internal action descriptors. This layer stores plans and approvals; it does not execute actions.

## Definition model
- Triggers: manual, internal audit event, or UTC interval schedule (60–10,080 minutes).
- Conditions: simple `input.field` references with equals, not_equals, contains, or in operators.
- Allowed actions: draft_task, draft_agent_job, request_approval.
- Every version is content-hashed and immutable after publication.
- New versions require the prior draft to be published or otherwise finalized.

## Run lifecycle
1. Publish a workflow version.
2. Request a manual run with a bounded JSON input object and optional idempotency key.
3. Conditions are evaluated against the supplied input snapshot.
4. Matching runs wait for independent owner/admin approval; non-matching runs are recorded as skipped.
5. The reviewer approves or rejects the exact snapshot. Approval is recorded as `approved_not_executed`.
6. The requester or an owner/admin may cancel a pending run.

## Security and integrity
- Workspace membership gates reads; owner/admin gates workflow creation, editing and publication.
- Run requests require editor-level workspace access.
- Requesters cannot approve their own runs.
- Workflow versions and run payloads are SHA-256 hashed.
- Idempotency keys cannot be reused with different inputs.
- Action types and condition fields are allowlisted; arbitrary code and URLs are rejected.

## Explicit exclusions
No event listener, scheduler, worker dispatch, arbitrary code, shell, external URL/API, email, social publishing, payments, unrestricted tools, paid model dispatch or Arena AI execution is enabled. An approved run remains a stored plan and does not create tasks or execute actions.
