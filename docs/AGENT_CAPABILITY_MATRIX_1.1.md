# Founding-agent capability matrix — v1.1.0

All 12 built-in founding-agent specs are version 1.1.0. The matrix is enforced by both job preparation and the approved tool executor. It is not a general-purpose data-access grant; every tool still checks its own action, data scope, workspace, approval and worker lease.

## Base grants for all 12 agents

- `division.workflow.draft`
- `agent.model.execute` — model rows remain disabled; this grant does not activate paid providers.
- `workspace.tasks.read`

## Additional grants by role

| Agent | Project read | SOP read | Create task |
| --- | --- | --- | --- |
| Chief Strategy | Yes | Yes | Yes |
| Venture Research | Yes | No | No |
| Business Architect | Yes | Yes | Yes |
| Finance | Yes | No | No |
| Marketing | Yes | No | No |
| Sales | Yes | No | No |
| Operations | Yes | Yes | Yes |
| People | No | No | No |
| AI Workforce Manager | Yes | Yes | Yes |
| Automation Engineer | Yes | Yes | Yes |
| Governance | Yes | Yes | No |
| Business Intelligence | Yes | No | No |

Task creation remains a human-review-required action; no agent can bypass owner/admin approval. SOP and project reads remain workspace-scoped.

## Version upgrade and stale jobs

Migration `0035_agent_capability_matrix.sql` upgrades built-in agent instances at spec v1.0.0 to v1.1.0. It does not rewrite custom specs or other agent IDs. Existing jobs still carrying v1.0.0 fail closed before model reservation/dispatch or tool execution; recreate them under v1.1.0 after reviewing the objective and scope.

Idempotency keys are bound to agent version, capability, action, data scope, requester and payload hash. A replay across a changed permission/spec boundary is rejected.

## Remaining work

This is a safer generic capability matrix, not the completed specialist tool system. Division-specific finance, CRM, marketing, people, analytics and governance tools; cross-agent delegation; swarm coordination; and role-specific output schemas are still required before calling the 12 divisions a fully autonomous specialist workforce.
