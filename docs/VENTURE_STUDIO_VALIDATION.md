# Venture Studio — structured validation and stage gates

Venture Studio builds on the existing workspace business records. It does not create a second CRM, project system, task engine, market-data feed, or approval system.

## Current scope

- One structured validation assessment per business record.
- Founder-entered problem hypothesis, target customer, value proposition, market assumptions, evidence/source notes, and risks/unknowns.
- Validation experiments with a hypothesis, method, success criteria, owner, due date, manually recorded result notes, and an outcome.
- A stage-gate request linked to the existing approvals table and review API.
- Independent owner/admin review; the requester cannot approve their own request.
- The business stage changes only when the linked stage-gate approval is approved. Rejection leaves the business stage unchanged.
- Assessment and experiment edits are locked while a stage-gate request is pending.
- Workspace-scoped audit events and export coverage.

## Stage transitions

- idea → validating or paused
- validating → building or paused
- building → launched or paused
- paused → validating or building
- launched → no further stage transition

Once a business has a Venture Studio assessment, direct business-stage edits are blocked. Stage changes must use the Venture Studio stage-gate flow. Existing businesses without an assessment retain the existing Business Builder stage-edit behavior.

## Evidence and automation boundaries

All assessment content, experiment methods, results, market assumptions, and source notes are manually entered by workspace members. MiFounders does not scrape or purchase market data, contact customers, send surveys, create financial forecasts, or independently verify evidence. A recorded experiment outcome is a team-entered record, not proof that an external claim is true.

Approval records an internal human decision only. An approved stage gate updates the internal business stage and audit trail; it does not launch a business, publish content, spend money, activate an AI provider, or execute external actions.

## Data and access

- All records are scoped to the owning workspace.
- Owners/admins create and edit assessments, experiments, and stage-gate requests.
- Workspace members may read records; viewers remain read-only.
- Experiment owners must be members of the workspace's organization.
- Stage-gate requests reuse existing approvals, requester self-review denial, and approval audit events.
- Venture assessments, experiments, and stage-gate history are included in workspace exports.
- Migration 0041 is forward-only and follows migration 0040.

## Explicit exclusions

No external market research, TAM/SAM/SOM calculation, verified market sizing, legal or regulatory opinion, valuation, investment recommendation, financial forecast, investor outreach, customer outreach, business registration, launch automation, or paid integration is included.
