# Automation Engine — Event Triggers, Schedules and Recovery

## Trigger sources
Published event-trigger workflows subscribe to an allowlisted set of internal audit events, including task creation, business creation, opportunity creation/stage changes, project creation, campaign submission, SOP publication and team creation.

Published schedule-trigger workflows use bounded UTC intervals from 60 minutes to 10,080 minutes. Missed intervals are coalesced into one due run rather than replaying an unbounded backlog.

## Durable outbox
- Matching audit events are copied into a workspace-scoped outbox in the same database transaction as the source audit record.
- The outbox captures the exact published workflow-version ID and name.
- Workers claim rows with leases; expired leases are recoverable after worker interruption.
- Failures are retried with bounded exponential backoff and moved to dead-letter after five attempts.
- Owners/admins can requeue dead-lettered events. Requeued events retain their original workflow-version snapshot.
- Event and schedule processing creates approval-gated run records only.

## Run and action boundary
The worker does not execute workflow actions. Matching runs enter `awaiting_approval`; non-matching runs are recorded as `skipped_condition`. A reviewer must approve or reject the exact immutable run snapshot. Approval remains `approved_not_executed` and does not create tasks, send communications, invoke external APIs, or run agent tools.

## Operations and audit
- The existing worker polls the event outbox and due schedules at a bounded interval.
- Event attempts, leases, processing state, errors, retries and completion timestamps are visible in Automation Engine.
- Workspace exports include workflow definitions, versions, runs and outbox history.
- Trigger enqueue, run creation, review and dead-letter requeue are auditable.

## Safety limits
Only reviewed internal event names, bounded schedules, simple input conditions and allowlisted declarative actions are accepted. There is no arbitrary code, shell command, external URL, unrestricted tool, email, social publishing, payment, or provider dispatch. Actions remain unexecuted until a separately designed and approved execution release exists.
