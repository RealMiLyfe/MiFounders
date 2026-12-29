# Legal holds and workspace retention controls

## Purpose
Expose the existing workspace retention-hold safeguard through Legal & Governance. This change reuses migration 0038 and the existing retention worker; it does not introduce another retention engine or change retention windows.

## Controls
- Workspace owners/admins can list, create and release legal holds.
- Holds may start immediately or at a future ISO-8601 timestamp; an optional end time must be later than the start.
- Every create/release operation writes an audit event. Audit details contain the hold ID and whether a reference/note was supplied, not the legal reason or case reference.
- Hold reasons and references are visible only to owners/admins and included in workspace export.
- A hold is active only during its configured interval and while it has not been released.
- Releasing a hold is explicit, owner/admin-only and audited. It does not run cleanup immediately.

## Existing retention policy surfaced in the UI
- Expired sessions: removed after expiry.
- Email action tokens: removed after expiry; consumed tokens after 30 days.
- Uncommitted planning previews: removed 30 days after expiry.
- AI planning usage counters: retained 90 days.
- Audit events, financial ledgers, business/operational records and agent-job history are not deleted by the ephemeral cleanup job.
- An active hold suspends all ephemeral cleanup for that workspace.

## API
- `GET /api/workspaces/{workspace_id}/retention-holds`
- `POST /api/workspaces/{workspace_id}/retention-holds`
- `POST /api/workspaces/{workspace_id}/retention-holds/{hold_id}/release`

## Data and security boundaries
- Uses the existing `workspace_retention_holds` table from migration 0038; no new migration.
- Hold endpoints require owner/admin role and workspace membership.
- Date-times must include a timezone; values are normalized to UTC.
- Hold reasons and references should contain only the minimum necessary legal reference information. Do not store privileged legal advice, credentials or unrelated personal information.
- Workspace export includes the hold register. Export files may contain confidential legal metadata and must be protected accordingly.
- This feature is an internal preservation control, not legal advice or a compliance certification.

## Validation
- Owner/admin-only access; non-admin member denial and cross-workspace isolation.
- Create, future/active/expired/released state, timezone and interval validation.
- Retention job suspension while active and normal ephemeral cleanup after release.
- Audit event coverage, workspace export and controlled browser smoke.
- SQLite, PostgreSQL least-privilege, staging Compose and Docker validation on the exact PR head.
