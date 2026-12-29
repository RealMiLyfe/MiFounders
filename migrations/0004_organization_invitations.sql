-- Organization invitations are email-bound, expiring records; acceptance requires an authenticated, verified matching account.
CREATE TABLE IF NOT EXISTS organization_invitations (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id),
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    email TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin','member','viewer')),
    invited_by TEXT NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL,
    accepted_by TEXT REFERENCES users(id),
    accepted_at TEXT,
    revoked_at TEXT,
    declined_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_org_invitations_email_pending ON organization_invitations(email,expires_at,accepted_at,revoked_at);
CREATE INDEX IF NOT EXISTS idx_org_invitations_workspace_pending ON organization_invitations(workspace_id,expires_at,accepted_at,revoked_at);