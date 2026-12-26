# Venture Studio — Structured Opportunity Validation

## Scope
Venture Studio now provides a structured validation brief attached to the existing workspace business record. It does not create a second venture registry or replace Business Builder, Sales & Growth, Operations Center, or the division workflow catalog.

## Assessment fields
- Customer problem and target customer
- Proposed solution and value proposition
- Alternatives and competitors
- Evidence collected by the workspace team
- Assumptions and risks
- Next validation experiment and success metric
- Current planning decision: explore, validate, build, hold, or stop

The decision is a planning label, not an approval, funding authorization, launch command, or investment recommendation.

## Data and controls
- Migration 0041 adds one workspace-scoped assessment per existing business record.
- Existing workspace membership checks protect reads; owner/admin checks protect writes.
- Create/update operations append audit events.
- Assessment records are included in workspace exports.
- No external research feed, web scraping, market-data claim, AI execution, or third-party integration is connected.
- No sensitive personal data should be entered into the free-text fields.

## Explicit non-goals
This wave does not implement market sizing, verified competitor intelligence, legal review, financial forecasts, investor readiness certification, customer outreach, payments, or experiment execution. The existing opportunity-validation agent workflow remains a planning scaffold; agent execution stays disabled.

## Experiments and stage-gate governance (migration 0044)

Venture Studio uses the canonical assessment created by migration 0041. Migration 0044 adds only two child tables—venture experiments and stage-gate requests—and does not recreate the assessment or add a second approval system.

Experiments are linked to the existing assessment and record a hypothesis, method, success criteria, optional organization-member owner, due date, manually entered result notes and an outcome. Terminal outcomes record a completion timestamp. Owners/admins may create or update experiments; workspace membership is checked on every request.

Stage-gate requests reuse the existing approvals table. Allowed transitions are idea → validating/paused; validating → building/paused; building → launched/paused; paused → validating/building; launched → no further transition. The requester cannot approve their own request. A pending request locks assessment and experiment edits. Direct business-stage edits are rejected once an assessment exists. Only an independent owner/admin approval changes the internal business stage; rejection leaves it unchanged.

Experiment and stage-gate records are included in workspace export. Audit events cover creation, updates, requests and review decisions. No external launch, spending, customer outreach, automation, or provider execution occurs.

Assessment content, experiment outcomes and evidence notes are entered by the workspace team. They are not independently verified market data, customer research, financial forecasts, legal opinions, or investment recommendations.