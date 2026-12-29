# Verified 12-Division Implementation Matrix

**Audit target:** `mifounders/swarm-wave-1` (PR #14 integration candidate), compared against the current UI, API, workflow catalog, agent registry and tests.  
**Purpose:** distinguish working foundations from complete product experiences so future work does not duplicate backend capabilities or overstate unfinished divisions.

## System-wide facts

- All 12 divisions are present in the navigation, backend division catalog, and versioned workflow catalog.
- All 12 have a deterministic specialist-routing policy. Tests cover policy generation and child-job dispatch across all 12 divisions.
- Division workflow creation produces persistent approval-gated jobs. Specialist children are independently approval-gated, bounded, workspace-scoped and idempotent.
- The worker supports claims, live leases, heartbeat renewal, bounded retry/recovery, execution receipts and audit events.
- The six registered tools are task creation, division-workflow drafting, metered agent output, and workspace task/project/SOP reads. There is no general shell, arbitrary HTTP, outbound email, CRM outreach, content publishing or payment execution tool.
- The LiteLLM-compatible metered model gateway is closed by default. It reserves workspace/platform budgets and credits before dispatch, settles usage, posts provider expense to the finance ledger, captures credits and validates versioned agent output contracts. No paid provider or Arena AI is enabled.
- Backend capability is ahead of the frontend in several areas: the authenticated agent-job APIs exist, but the current single-page UI does not provide a complete job queue/result console.

## Division-by-division status

| Division | Verified existing experience | Not yet a complete product experience | Priority |
| --- | --- | --- | --- |
| Founder HQ | Workspace command dashboard, planning preview/commit, priorities, portfolio, open tasks, approval count, agent summary and onboarding. Planning is deterministic by default; optional AI preview is consent-gated and sends objective text only. | Unified decision cockpit across all venture, people, finance, risk and workforce records; full parent-job and specialist-result overview. | P2 |
| Venture Studio | Business/portfolio references, tasks, Opportunity Validation workflow, deterministic specialist plan and research-role routing. | Research workspace, source/evidence capture, market/competitor data connectors, validation experiment tracking and decision history. | P1 |
| Business Builder | Business records, milestones, tasks, launch blueprint workflow and Business Architect routing. | Structured business model, offer/customer journey, launch readiness, entity/compliance checklist and integrated execution milestones. | P1 |
| Financial Command | Live application surfaces for finance dashboard, double-entry journal entries, ledger audit verification, billing orders/subscriptions, Whop sandbox status, AI budgets/costs by agent, venture contribution and payout reconciliation. | Accounting/bank feed integration, full invoice/expense workflows, tax and processor-fee close, independently accepted Whop sandbox end-to-end reconciliation. | P1 |
| Marketing Studio | Manual contact relationship summary and Campaign Draft workflow with Marketing agent routing. | Campaign entities, audience/segment management, asset/content lifecycle, channel connections, approvals, scheduling, publishing and attribution. UI explicitly says no campaign, audience or channel source is connected. | P0 |
| Sales & Growth | Workspace contacts, manual opportunities/stages/optional estimates, CRM list/edit flows and Sales Pipeline Review workflow. | Connected CRM, pipeline automation, communication sequences, lead source attribution, forecasting and customer outreach. | P1 |
| Operations Center | Tasks, projects, milestones, task dependencies, SOP versioning/publishing/archive and process-improvement workflow. | Vendor/asset management, operational service levels, process automation, recurring schedules and continuity runbooks in-product. | P1 |
| People & Teams | Workspace member directory, roles, invitations, assigned/open task counts and Team Onboarding workflow. Access controls live in Governance. | Full team/role assignment management, onboarding records, skills/training plans, capacity planning, HR, payroll and time tracking. UI explicitly says there are no HR/payroll/time-tracking records. | P1 |
| AI Workforce | 12 founding specs, workspace agent registry/lifecycle, capability grants, output schemas, worker runtime, delegation policy, specialist child jobs and authenticated job APIs. | User-facing job queue, parent/child lineage, approval requests, execution progress, result viewer, retry/recovery controls and per-agent performance/health console. Current UI primarily exposes registry/spec lifecycle and still contains stale “no model or tool execution” messaging. | P0 |
| Automation Engine | 12 versioned division workflows, manual triggers, persistent approval-gated jobs, specialist routing, worker leases, retries/recovery and audit events. | Visual workflow canvas, trigger/condition/action editor, schedules, connector catalogue and automation run console. Current UI's durable workflow history is the older planning `workflow_runs` surface, not the newer `agent_jobs` lifecycle. | P0 |
| Legal & Governance | Authentication/session controls, organization membership, invitations, roles, owner/admin approval review, audit trail, export, retention scheduler and legal-hold foundation. | Policy authoring/versioning, legal case/obligation register, retention-rule management UX, evidence/legal-hold administration UX and formal compliance evidence workflows. | P1 |
| Intelligence & Analytics | Stored-record counts, task completion/open counts, contact/opportunity counts, manual pipeline stage counts, and a separate Financial Command dashboard. Metrics carry non-revenue caveats. | Cross-division KPI definitions, period comparisons, drill-down to source records, venture-level operating dashboards, workforce efficiency, campaign attribution and validated forecasts. | P0 |

## Evidence in the current integration branch

- `app/divisions.py`: authoritative 12-division catalog.
- `app/division_workflows.py`: one versioned manual workflow for each division.
- `app/agents/specialist_plans.json` and `app/agents/delegation_policy.json`: bounded division-to-specialist routing.
- `app/main.py`: authenticated division workflow and agent-job APIs, finance ledger/dashboard APIs, workspace record APIs and governance controls.
- `app/agent_delegation.py`, `app/agent_job_store.py`, `app/worker.py`: delegated job lifecycle, persistent queue, worker lease/heartbeat and recovery.
- `app/agent_model_gateway.py`, `app/ai_credit_meter.py`, `app/finance_ledger.py`: metered provider dispatch, credit reservation/settlement and finance ledger posting.
- `app/static/app.js`: current product UI; includes the explicit Marketing, People, Venture, AI Workforce, Automation and Analytics limitations noted above.
- `tests/test_app.py`: all-12 policy generation and all-12 specialist dispatch tests, plus parent/child completion/failure/cancellation and retention isolation tests.
- `docs/AI_WORKFORCE_API_AND_DIVISION_WORKFLOWS_V1.md`: authenticated API, output contracts, specialist policy and delegation documentation.

## No-duplicate implementation sequence

### Wave A — Surface the backend that already exists (first)

1. Build an AI Workforce job console on existing `/api/agent-jobs`, job detail, event, children, audit verification, review and cancellation endpoints.
2. Build an Automation Engine run console on existing division workflow catalogue and job APIs. Clearly separate old planning `workflow_runs` from agent `agent_jobs`; do not label the former as the latter.
3. Update stale AI Workforce/Automation copy so it accurately describes approval-gated deterministic tools, the worker, and disabled-by-default paid model execution.
4. Add browser regression for parent/child visibility, approval, status, result receipt, cancellation and audit verification.

### Wave B — Complete the most visibly missing division workflows

1. Marketing Studio: campaigns, audience segments, assets/content, approvals, channel adapters and attribution; start with local-first records and no external publishing.
2. People & Teams: team directory and assignments, onboarding/training records and capacity views; do not introduce payroll or sensitive employee profiling without separate requirements and privacy review.
3. Venture Studio / Business Builder: evidence-backed research, experiments, venture stages, launch checklist and decision history.
4. Sales & Growth: pipeline stage transitions, activity/follow-up records and integration boundaries; outbound communication remains approval-gated and disabled until explicitly authorized.

### Wave C — Complete cross-division intelligence and controls

1. Intelligence & Analytics: versioned metric definitions, period snapshots, source-linked drill-downs and explicit caveats for incomplete data.
2. Legal & Governance: policy versioning, control owners, retention-rule and legal-hold administration with auditable evidence.
3. Operations Center: recurring procedures, vendors/assets and automation schedules only after the shared workflow engine supports them.
4. Founder HQ: consolidate validated cross-division signals after each underlying division produces authoritative records.

## Acceptance rules

- A navigation tile, workflow definition, specialist policy or placeholder panel is not proof of a complete division.
- Reuse existing workspace-scoped records, APIs, approvals, worker queue, metering and audit services. Extend them rather than creating parallel subsystems.
- New tools require explicit registry entries, least-privilege capabilities, schema validation, workspace scoping, approval policy, idempotency and audit tests.
- New migrations must be forward-only after migration 0038 and must pass SQLite and PostgreSQL.
- External integrations and side effects remain disabled until separately approved.
- Do not claim a division complete until its primary user journeys, empty/error/loading states, authorization boundaries, browser regression and source-linked metrics pass.
- Do not merge, deploy, open beta, enable paid providers or activate Arena AI as part of this UI/product completion wave.

## Current recommendation

Start Wave A. The backend already supports substantially more than the current UI exposes. Surface and validate that existing capability before building new backend orchestration or duplicate job tables. Then prioritize Marketing Studio, People & Teams and Intelligence & Analytics because their current experiences are the clearest gaps against the approved 12-division product definition.
