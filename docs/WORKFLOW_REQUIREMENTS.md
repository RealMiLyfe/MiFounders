# Workflow requirements and technology decision gate

**Status:** requirements baseline only. No queue, orchestration engine, scheduler, worker, or provider has been selected. The current `workflow_runs` rows record confirmed plans; they are not executable jobs.

## Current boundary

- A confirmed planning preview is saved as tasks plus one immutable, idempotent workflow-plan record.
- The plan record stores a canonical payload digest, creator, source preview, timestamps, task IDs, and `planned`/`cancelled` state.
- A planning-linked review is a separate human decision, tied to the exact payload digest and a 24-hour expiry. It is not an execution grant.
- Cancellation applies only before any dispatch and does not delete saved workspace tasks.
- No job consumer, remote call, tool adapter, side effect, retry loop, scheduler, or dead-letter queue exists. No task or role description can initiate work.

## Unknowns that block technology selection

Do not invent these values. Gather from product owners, expected user cohort, and deployment/SLO requirements before selecting a system:

- Typical and peak workflow creation rate, concurrent runs, payload sizes, and growth horizon.
- Required start latency, completion latency, availability, recovery-point and recovery-time objectives.
- Whether workflows must survive database/provider outages, deploys, and region loss; acceptable data-loss window.
- Deployment topology, supported PostgreSQL version, connection limits, worker count, hosting constraints, and operator coverage.
- Which workflows are long-running, scheduled, human-paused, multi-step, compensatable, or parallel; maximum duration and fan-out.
- Whether ordering is needed per workspace/resource and how fairness, quotas, and noisy-neighbor limits work.
- Retention, privacy, audit-log, data residency, export/deletion, and encryption requirements for payloads/results.
- Provider-specific idempotency support and reconciliation method for ambiguous outcomes after a network timeout.
- Cost/operational burden and acceptable vendor dependence.

## Required semantics before any worker is enabled

1. **Durability:** transactionally persist intent before dispatch; define accepted, running, terminal, and operator-repair states. A committed record must not be silently lost on process restart.
2. **Idempotency and deduplication:** scope idempotency keys, retain them for a documented period, bind them to canonical payload hashes, and reject key reuse with a different payload. Prove no duplicate side effect after timeout/replay.
3. **Concurrency and ordering:** use compare-and-set/lease ownership with expiry and fencing; define per-workspace concurrency, ordering, fairness, and stale-worker behavior.
4. **Retries:** classify retryable/permanent failures, cap attempts, use bounded exponential backoff with jitter, honor provider retry hints, and distinguish retry from compensation. Never retry an ambiguous non-idempotent action blindly.
5. **Timeout and cancellation:** specify per-step deadlines, heartbeat/lease recovery, cancellation races, and behavior for already-started effects. Cancellation is not rollback.
6. **Dead-letter and repair:** store redacted failure class and attempt history; define operator replay/repair permissions, approval renewal, and an auditable reason. Do not expose secrets in run history.
7. **Human authorization:** bind approval to a canonical action payload, workspace, actor, scope, expiry, and policy version. Any payload/scope change invalidates approval. Enforce separation of duties, revocation, and an emergency stop at dispatch time.
8. **Observability:** record run/step identifiers, timestamps, attempt numbers, authorization references, provider references, and redacted outcomes. Define queue-depth/age alerts and incident ownership.
9. **Safety:** begin in a sandbox with reversible allow-listed actions, dry-run, action caps, rate limits, kill switch, and reconciliation. High-impact categories remain disabled without explicit policy.

## Technology decision gate

After the unknowns above are answered, compare (at minimum) a Postgres-backed queue, a managed queue plus relational run ledger, and a dedicated workflow orchestration service. Evaluate transaction boundaries, delivery guarantees (typically at-least-once), idempotency/reconciliation, human waits, cancellation, migrations, operations/on-call, security/data residency, cost, and exit/migration strategy. Record evidence and a rollback plan before implementation. Do not select a product by familiarity or treat the current relational plan table as a completed queue.

## Verification gate

Before enabling any action, test crash/restart at every transition; duplicate delivery; key reuse with changed payload; concurrent claims; expired leases; provider timeout after remote success; approval expiry/revocation while queued; payload edit; cancellation before/during/after dispatch; retry exhaustion; dead-letter repair; partial multi-step completion; kill switch; and audited operator replay. Verify the target provider's idempotency and reconciliation behavior in a sandbox. No production side effects until independent security review and restore/incident drills pass.