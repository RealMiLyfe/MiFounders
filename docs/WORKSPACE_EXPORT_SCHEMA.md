# Workspace Export v2

## Contract

Endpoint: `GET /api/workspaces/{workspace_id}/export`

Format: `mifounders-workspace-export-v2`

The export is scoped to the requested workspace and its owning organization. It includes operational records, governance records, AI workforce execution history, finance/ledger records, AI usage/cost records, billing/subscription records, and linked provider payout records.

The export response is marked `Cache-Control: no-store` and includes a warning that exported workspace data may be confidential. Only workspace owners and admins may export the complete workspace bundle; ordinary members and viewers are denied. Do not place exports in public or shared locations without authorization.

## Included records

### Organization and people
- Workspace identity.
- Organization memberships with user ID, display name, email and role.
- Workspace invitations with invited email, role, inviter, expiry and acceptance/revocation/decline timestamps.
- Agents, agent specifications and their version history.
- Workspace teams and team assignments.

### Founder, venture and operations
- Businesses, milestones, tasks, task comments, dependencies, projects and project status history.
- Venture assessments, experiments, stage-gate requests and business blueprints.
- Contacts, opportunities, opportunity activities and stage history.
- SOP documents and versioned SOP content.
- Planning previews and committed workflow plans.

### AI Workforce and automation
- Agent jobs, job events, parent/child delegation links and tool-execution result records.
- AI agent model outputs and workspace planning-usage counters.
- Approvals, workflow runs, automation workflows, workflow versions, workflow runs and event-outbox records.
- Workspace retention holds and workspace audit events.

### Finance and monetization
- Chart of accounts, journal entries, journal lines and finance audit-chain events.
- Revenue events and their linked journal references.
- Billing orders, subscriptions, entitlements, refunds, workspace payout allocations and the provider payout records linked to those allocations.
- Whop resolution-center cases and scheduled subscription-cancellation state.

### AI cost and credits
- AI model requests and usage settlements.
- Model catalog entries and price versions referenced by this workspace's requests.
- Model privacy approvals for models referenced by this workspace's requests.
- Workspace, venture and workspace-agent cost budgets. Account-wide user budgets and platform-wide budgets are excluded because they are not workspace-owned.
- Cost reservations, AI credit accounts/events, credit reservations/events, credit lots, lot events and reservation-to-lot allocations.

## Scope and privacy rules

- Workspace-owned tables are filtered by the requested `workspace_id`.
- Tables without a workspace key are included only through an explicit join or subquery to workspace-owned records (for example refunds through billing orders, payout records through workspace payout allocations, and model/price/privacy records through model requests).
- Platform-scoped and account-wide user-scoped budgets are excluded; only workspace-owned, venture-linked and workspace-agent-linked budgets are included.
- Provider-global webhook payload records are excluded because they have no workspace key and may contain other workspaces' data.
- Global worker heartbeat records are excluded because they are infrastructure liveness data, not workspace-owned records.
- Authentication sessions, password material, email verification/reset token hashes, and rate-limit state are never exported.
- The billing checkout purchase URL is deliberately omitted; provider IDs and transaction state are included.
- AI model request exports include hashes, token counts, provider request IDs, pricing references and costs, not raw prompts.
- Job payloads, model outputs, SOP content, invitation emails and finance records may contain confidential workspace information. The export notice requires secure handling.

## Validation

The export contract is covered by tests that assert the v2 keys, finance journal/account export, model usage and price references, and workspace scoping. Whop resolution and cancellation tests assert the new billing state is exported. A schema change that adds a workspace-owned table must update this document and the export implementation/test in the same change.

## Known exclusions and limitations

- Provider-global webhook payloads are not part of a workspace export; their event IDs/outcomes remain in the provider event store and are not exposed across tenants.
- Global worker heartbeat records are not exported.
- The export is a data portability bundle, not a restorable database backup. Backup/restore and legal-hold verification remain separate release gates.
