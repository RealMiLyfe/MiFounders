# Automation Engine — event and schedule trigger processing

## Trigger types
- **Manual**: a workspace editor requests a run directly.
- **Internal event**: subscribes to a bounded allowlist of MiFounders audit events: `task.created`, `business.created`, `opportunity.created`, `opportunity.stage_changed`, `project.created`, `marketing.campaign_submitted`, `sop.published`, and `people.team_created`.
- **Schedule**: recurring interval from 60 to 10,080 minutes (one hour to seven days), evaluated in UTC. Missed intervals are coalesced into one due run rather than generating a catch-up burst.

## Event outbox and recovery
- The existing audit helper is the source of event truth; no second event bus is introduced.
- Only allowlisted audit events are copied into `automation_event_outbox` when a matching published event subscription exists. Each outbox row captures the exact workflow-version ID and workflow name that subscribed at event time; later edits or publication of a new version do not rewrite pending event work.
- Outbox processing uses atomic claims, worker identity, lease expiry, bounded retry/backoff and dead-letter status after five attempts.
- An expired processing lease is reclaimable. Run insertion and marking the outbox item processed happen in one database transaction, so a crash cannot commit one without the other.
- Each event/workflow-version combination has a deterministic idempotency key. The outbox row and run snapshot retain the original version even if it is superseded before delivery.
- Event inputs contain only event metadata and explicitly allowlisted record identifiers/stage values; no contact details or full record payloads are forwarded.

## Schedule semantics
- The existing opt-in MiFounders worker checks due schedules alongside its existing job and retention loops.
- A due tick is claimed by conditional update of `next_trigger_at`; the next due time and run record commit atomically.
- Multiple workers cannot claim the same due tick. A crash rolls back both the schedule advance and run insertion.
- Missed intervals are coalesced to one run, with the next time set to current UTC time plus the configured interval.

## Approval and execution boundary
- Event and schedule triggers create run records only.
- Conditions are evaluated against bounded trigger inputs. A non-match is recorded as `skipped_condition`.
- A matching run enters `awaiting_approval` and requires an independent owner/admin review.
- Approval records `approved_not_executed`; it does not execute the stored action plan.
- No arbitrary code, shell, URL, external API, email, publishing, payments, paid model dispatch or Arena AI call is allowed.
- The existing AI Workforce worker is reused only for trigger orchestration. No separate automation worker or action executor is created.

## Operational controls
- Worker remains opt-in and disabled unless its existing `MIFOUNDERS_WORKER_ENABLED=true` control is explicitly configured.
- Outbox attempts and dead letters are durable for inspection and later recovery tooling.
- Event types, interval bounds, input fields and action descriptors are allowlisted and versioned in code/schema.
