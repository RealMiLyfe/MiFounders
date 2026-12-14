# Authenticated AI Workforce API and Division Workflows

## What is connected

The workspace session system now protects the workforce registry, division workflow catalog, job queue, job details, event history, and human-review endpoints. These endpoints use the existing opaque MiFounders session cookie or supported bearer session token. Cookie-authenticated state changes retain the existing CSRF and same-origin checks.

- `GET /api/workspaces/{workspace_id}/workforce/registry` returns the 12 founding agent specifications, their workspace instances/status, the division mapping, and the capability catalog.
- `GET /api/divisions/workflows` returns all 12 versioned division workflow definitions.
- `POST /api/divisions/{division_id}/workflows` creates a persistent job for the division's assigned active founding agent. Supports the `Idempotency-Key` header.
- `GET /api/agent-jobs?workspace_id=...` lists workspace-scoped jobs.
- `GET /api/agent-jobs/{job_id}?workspace_id=...` and `/events` read a job and its append-only lifecycle history.
- `POST /api/agent-jobs/{job_id}/review` requires a workspace owner/admin distinct from the requester. Approval is bound to the job payload hash.

## Division-to-agent workflow mapping

| Division | Founding agent | Workflow |
| --- | --- | --- |
| Founder HQ | Chief Strategy Agent | Founder Weekly Priorities |
| Venture Studio | Venture Research Agent | Opportunity Validation |
| Business Builder | Business Architect Agent | Business Launch Blueprint |
| Financial Command | Finance Agent | Cashflow Review |
| Marketing Studio | Marketing Agent | Campaign Draft |
| Sales & Growth | Sales Agent | Sales Pipeline Review |
| Operations Center | Operations Agent | Process Improvement |
| People & Teams | People Agent | Team Onboarding |
| AI Workforce | AI Workforce Manager | Registry Review |
| Automation Engine | Automation Engineer Agent | Workflow Design |
| Legal & Governance | Governance Agent | Control Review |
| Intelligence & Analytics | Business Intelligence Agent | Performance Intelligence Brief |

Each workflow has a trigger, required inputs, ordered steps, expected outputs, and an assigned founding agent. The first release uses manual triggers. A workflow request creates an `awaiting_approval` job and records the payload hash and lifecycle event. The division workflow drafting capability is explicitly allowlisted and review-gated.

## Worker gateway

The internal worker routes are not user-session routes:

- `POST /internal/agent-jobs/{job_id}/claim`
- `POST /internal/agent-jobs/{job_id}/complete`
- `POST /internal/agent-jobs/{job_id}/fail`

They require `X-MiFounders-Worker-Token`, a configured `MIFOUNDERS_WORKER_TOKEN` of at least 32 characters, and a configured `MIFOUNDERS_WORKER_ID`. The worker identity comes from server configuration, not a caller-supplied ID. The gateway fails closed with 503 when not configured and 401 for invalid credentials. Claims use bounded leases; completion/failure is accepted only from the worker holding the unexpired lease.

## Safety and implementation boundary

The routes connect registry -> division workflow -> durable job -> human review -> authenticated worker lifecycle. This does not yet invoke an LLM, call an external tool, send email, publish content, make purchases, transfer funds, or modify third-party systems. Worker completion currently accepts a structured result from the authenticated worker; a separately reviewed model/tool gateway and production worker process must be added before autonomous execution is enabled.

## Verification checklist

- Both SQLite and PostgreSQL CI suites must pass on the final PR head.
- All 12 divisions must create distinct approval-gated jobs when their assigned founding agent is active.
- Anonymous requests to the workspace registry and division catalog must fail with 401.
- Cross-workspace reads must remain isolated.
- Requesters cannot approve their own jobs; owner/admin review is required.
- Worker gateway must reject missing configuration and invalid tokens.
- A claimed job can only be completed by the configured worker identity while its lease remains valid.


## Current approved tool registry

The initial two internal tools have been expanded to six registered actions. Every action is approval-bound, rechecks the agent's current capability grant and live worker lease, validates an allowlisted argument schema, and writes a job-keyed execution receipt.

| Tool | Access | Behavior |
|---|---|---|
| `workspace.task.create` | Write, approval required | Create one task in the current workspace. |
| `division.workflow.draft` | Draft, approval required | Produce a deterministic draft from the versioned division workflow. |
| `agent.model.generate` | Metered model call, approval required | Generate bounded JSON analysis through LiteLLM; reserve budget and credits, settle actual usage, post the expense to the authoritative finance ledger, and persist a job-keyed result. |
| `workspace.task.list` | Read, approval required | Read at most 50 task summaries in the current workspace. |
| `workspace.project.list` | Read, approval required | Read at most 50 project summaries in the current workspace. |
| `workspace.sop.list` | Read, approval required | Read at most 50 SOP titles/status/version summaries in the current workspace; SOP body content is not returned. |

No shell, arbitrary Python, unrestricted HTTP, external email, CRM outreach, publishing, payment, or access-control mutation tool is registered. Adding an integration requires a dedicated capability, schema, permission review, tenant-scope check, idempotency receipt, and tests before it can be enabled.


## Specialist output contracts

The 12 founding agents now have version-matched output contracts in `app/agents/output_schemas.json`. Each contract requires three division-specific deliverables in addition to the shared bounded summary and recommendations. The model gateway includes the trusted contract in the system prompt and rejects missing, extra, oversized, or wrong-agent deliverables before storing a successful output receipt. The contract version must match the assigned agent spec version; a future spec change must update its output contract and tests together.

This is an output-validation boundary, not an inference backend. Paid provider execution remains disabled by default; no provider calls or charges are implied by these contracts. Deterministic workflow drafts remain explicitly labeled as deterministic.


## Bounded agent-to-agent delegation (migration 0036)

The workforce now supports persisted parent/child job relationships. Delegation is available only through the authenticated worker route:

- `POST /internal/agent-jobs/{job_id}/delegate` creates a child job under the active parent worker lease.
- `GET /api/agent-jobs/{job_id}/children?workspace_id=...` lists child jobs within the authorized workspace.
- `POST /api/agent-jobs/{job_id}/cancel` lets an owner/admin cancel an unstarted job and its unstarted descendants. A parent with a running child cannot be cancelled; the child must first finish or fail.

The source agent must have the explicit `agent.delegate` permission in `app/agents/delegation_policy.json`; the target agent must be active in the same workspace, be explicitly listed in the source agent's allowed-target set, run the current founding-agent version, and hold the requested capability in the capability catalog. The requested action and data scope are revalidated using the same policy as ordinary job preparation. A child is a normal durable job and retains its own approval requirement; delegation does not approve the child.

The current hard limits are three delegation levels and four children per parent. Child records carry parent lineage and the requested/approved capability. Required children gate parent completion: a parent that finishes its own work moves to a non-claimable waiting state until all required children succeed. A required child failure or cancellation fails the parent; successful completion of the final required child closes the waiting parent. Optional children do not block parent success.

The append-only hash-linked job event stream records child creation, delegated lineage, parent waiting, required-child failure, aggregate parent completion, review decisions, and cancellation. The owner/admin cancellation route also writes the workspace audit record. A running child is never silently orphaned by parent cancellation.

**Orchestration path:** the approved Founder HQ workflow accepts an optional `inputs.specialist_tasks` array with one to four entries. Each entry contains an allowlisted `agent_spec_id`, a bounded objective, optional explicitly shared context, and a required/optional flag. The Chief Strategy agent dispatches those as ordinary `agent.model.execute` child jobs under its active lease. The source must hold the versioned `agent.delegate` grant; each target must be active, allowlisted, and hold the model-execution capability. Every child remains independently approval-gated. Stable parent/index idempotency keys prevent duplicate child jobs on orchestration retries.

When the parent finishes its own deterministic workflow draft, it waits while required specialist jobs are pending. When all required children succeed, their structured results are consolidated into the parent result; required-child failure fails the parent. Combined output is size-bounded and fails closed on overflow. The worker still does not invent a specialist plan: targets and bounded subtasks must be explicitly supplied in the approved Founder HQ workflow inputs. This is controlled orchestration, not unrestricted autonomous delegation.

**Provider boundary:** specialist child jobs cannot execute until a workspace owner/admin approves them. Even after approval, the metered gateway remains disabled unless independently configured with provider credentials and funding. No paid provider calls, charges, or fake usage are created by this orchestration path.

## Policy-generated specialist plans across all divisions

Every division workflow now has a specialist routing policy in app/agents/specialist_plans.json. When a founder does not supply an explicit specialist task list, the worker deterministically selects up to four specialist roles for that division, frames bounded tasks from the approved objective, and checks which target agents are active in the same workspace. The planner is deliberately labelled deterministic_policy with model_used=false: it is not an LLM-generated plan and incurs no provider cost.

All twelve founding agents hold the explicit agent.delegate grant, while app/agents/delegation_policy.json restricts each division agent to its mapped specialist targets. Child jobs use the target's existing agent.model.execute capability, remain separately approval-gated, and are idempotent by parent job plus target agent. If a mapped specialist is not active, it is reported as unavailable; the division draft can still complete without silently inventing a specialist result. A founder-supplied specialist task list remains an optional explicit override, not a requirement.
