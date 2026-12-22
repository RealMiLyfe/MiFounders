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
