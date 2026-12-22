# MiFounders privacy and data lifecycle controls

## Scope

MiFounders separates short-lived operational records from founder/workspace records,
financial records, and audit evidence. The retention runner is deliberately limited
to ephemeral records. It does not delete business data, agent jobs, ledger entries,
payment/revenue events, or audit history.

## Current retention schedule

| Data class | Retention |
| --- | --- |
| Browser sessions | Delete when expired |
| Email verification and password-reset tokens | Delete when expired; consumed tokens are removed after 30 days |
| Uncommitted planning previews | Delete 30 days after expiry; committed previews remain linked to workflow history |
| Authentication rate-limit fingerprints | Global fingerprints are not deleted by a workspace-owner cleanup action |
| Daily AI planning usage counters | Retain 90 days |
| Audit events and financial ledger records | Not deleted by the ephemeral retention runner |

These periods are implementation defaults, not a legal hold or regulatory retention
determination. Operators must review applicable contractual, accounting, tax, privacy,
and dispute obligations before changing them.

## Trigger and authorization

The long-running worker automatically runs the same cleanup once per 24-hour
period across all workspaces. A database-backed lease prevents multiple worker
replicas from running the scheduled sweep at the same time; if a worker crashes,
the lease expires and a later worker can retry. The cleanup remains idempotent.
The worker must be enabled for automatic scheduling.

An authenticated organization owner can also trigger cleanup scoped to that workspace and its members' ephemeral authentication records using:

`POST /api/admin/data-retention/run?workspace_id=<workspace-id>`

The operation is owner-only and requires the normal authenticated, CSRF-protected
browser request. Workspace previews and AI counters are filtered by workspace ID;
sessions and email tokens are filtered to users belonging to that workspace's
organization. Global rate-limit fingerprints are not touched by this endpoint.
The response contains aggregate deletion counts and the active policy, not deleted
values, tokens, fingerprints, prompts, or customer records.
The cleanup is safe to repeat. The scheduler records only its lease and last successful run timestamp; it does not store deleted values or tenant payloads.

## Workspace export inventory

`GET /api/workspaces/{workspace_id}/export` returns JSON format
`mifounders-workspace-export-v1`. The bundle contains exactly these top-level
collections and metadata:

- `workspace`: workspace ID, name, and organization ID.
- `businesses`: business name, stage, description, objective, owner, target date, timestamps.
- `tasks`: title, description, division, status, priority, due date, assignee ID/name, timestamps.
- `task_comments`: task ID, author ID, comment body, timestamp.
- `business_milestones`: business ID, title, due date, status, owner, notes, creator, timestamps.
- `task_dependencies`: task/dependency IDs, creator, timestamp.
- `project_status_history`: project ID, status transition, actor, timestamp.
- `contacts`: contact name, email, company, role, relationship, notes, creator, timestamps.
- `opportunities`: contact ID, deal name, stage, estimated value in cents, currency, expected close date, notes, creator, timestamps.
- `projects`: name, description, status, owner, due date, creator, timestamps.
- `sops`: SOP/document IDs, current version, status, and versioned title/content/authorship/timestamps.
- `approvals`: action, summary, status, requester, workflow link, payload hash, expiry, timestamp.
- `workflow_plans`: creator, source preview ID, idempotency key, payload hash, state, task IDs, timestamps.
- `audit_events`: event ID, actor, event type, details, timestamp.

The export intentionally excludes user password hashes, session/token hashes,
live sessions, API keys, provider credentials, and raw authentication secrets.
It does include customer/contact personal data, business notes, SOP content,
approval summaries, and audit details. Treat the file as confidential personal
and business data. Responses use `Cache-Control: no-store`; that does not protect
a downloaded copy after it reaches the client.

## Legal holds

Migration `0038_workspace_retention_holds` adds explicit workspace hold records.
An active, unreleased hold whose start/end window includes the current time
suspends all ephemeral retention for that workspace. A hold prevents deletion;
it does not itself create an immutable archive or override independent legal
retention duties. Hold creation/release is currently an operator-controlled
database operation, not a self-service API. Restrict DB access, record the
matter/reference and authorized actor, preserve the hold row, and require a
second-person review before release. Do not delete a held workspace or its
underlying records. A future admin workflow must add approval and audit logging.

## Export and deletion boundaries

- Workspace export remains available to workspace members and contains sensitive
  workspace content. Exports must be stored and shared securely.
- Workspace/account deletion is not implemented by this retention runner.
- Financial ledger, credit, subscription, payout, provider-cost, and reconciliation
  records must not be cascaded away as ordinary profile data. A future account or
  workspace deletion workflow must preserve legally required financial evidence,
  detach or pseudonymize personal identifiers where appropriate, enforce legal
  holds, and provide a reviewable deletion receipt.
- Audit events are retained. The current hash chain is tamper-evident but is not
  an independently administered immutable archive.

## Release checks still required

Before public beta, validate the retention operation and scheduler on SQLite and PostgreSQL,
test concurrent worker claims and crash recovery, define an approved account/workspace deletion process,
complete backup and restore drills, document incident/legal-hold handling, and
review the policy with qualified privacy/accounting counsel. The cleanup endpoint
does not itself establish regulatory compliance.
