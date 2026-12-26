# Sales & Growth — opportunity pipeline and activity history

Sales & Growth builds on the existing workspace-scoped contacts and opportunities. It does not introduce a second CRM, external messaging provider, or revenue ledger.

## Opportunity operating record

Each opportunity may have an organization-member owner, an optional estimated amount, expected close date, next step, follow-up date, linked contact, and internal notes. Estimates remain manual planning values; they are not recognized revenue, invoices, cash, or a forecast.

## Activity history

Migration 0045 adds manually recorded opportunity activities with type, subject, details, occurrence time, author, and audit event. Activity types include note, call, meeting, email (record only), and follow-up. No email, call, meeting, or customer message is sent by the application.

## Pipeline history

Stage changes are captured in an append-only stage history record with from-stage, to-stage, actor, and timestamp. The current pipeline stages remain qualification, proposal, negotiation, won, and lost. The initial stage is recorded when an opportunity is created.

## Access and export

Owners/admins create and edit opportunities and log activities. Workspace members can read records; viewers remain read-only. Opportunity ownership must reference an organization member. Activity and stage history are included in workspace exports and all writes are audited.

## Explicit boundaries

No customer outreach, email delivery, calendar scheduling, CRM synchronization, external enrichment, lead scoring, automatic follow-up reminders, financial recognition, or paid integration is included.