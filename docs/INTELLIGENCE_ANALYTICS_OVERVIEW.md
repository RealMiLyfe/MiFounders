# Intelligence & Analytics — Operational Overview

## Purpose
Provide a workspace-scoped, current-state view of operating records across the 12 MiFounders divisions. This is an internal operational snapshot, not an external analytics product or financial reporting system.

## Included indicators
- Business counts by current internal stage.
- Task counts by status and division.
- Open tasks overdue and due in the next seven calendar days.
- Contact and opportunity record counts.
- Opportunity counts by manual pipeline stage.
- Project counts and active projects.
- Pending approval and published SOP counts.
- Opportunity follow-ups overdue and due in the next seven calendar days.

## Data boundaries
- Every request requires membership in the requested workspace; no cross-workspace aggregation is performed.
- The snapshot is calculated from records already stored in MiFounders. No external analytics, CRM, accounting, advertising, payment or provider source is queried.
- Opportunity estimates are excluded. They are not revenue, recognized income, receivables or a forecast.
- No profitability, conversion rate, customer acquisition cost, lifetime value or other unsupported business-performance metric is inferred.
- Due-date indicators are reminders based on stored dates only. No message, notification or follow-up action is sent.
- Counts represent recorded data quality and completeness as much as activity. Empty or incomplete records should not be interpreted as zero real-world activity.

## Implementation
- Read-only endpoint: `GET /api/analytics/overview?workspace_id=...`
- Uses the existing workspace membership guard and current database records.
- No schema migration, duplicated source table, external service, paid model call or automated execution is introduced.
- Workspace data export remains the source for full record-level portability.

## Acceptance checks
- Workspace isolation and not-found behavior for non-members.
- Correct current-state counts and date-based overdue indicators.
- Explicit metadata that opportunity estimates are excluded and financial performance is not provided.
- SQLite, browser/SMTP, PostgreSQL least-privilege, staging Compose and Docker validation on the exact branch head.
