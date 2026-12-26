-- Durable event outbox for the existing audit stream and recoverable scheduled trigger processing.
CREATE TABLE IF NOT EXISTS automation_event_outbox (
 id TEXT PRIMARY KEY,
 audit_event_id TEXT NOT NULL REFERENCES audit_events(id) ON DELETE CASCADE,
 workflow_version_id TEXT NOT NULL REFERENCES automation_workflow_versions(id) ON DELETE CASCADE,
 workflow_name TEXT NOT NULL,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 event_type TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('pending','processing','processed','dead_letter')),
 attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
 available_at TEXT NOT NULL,
 claimed_by TEXT,
 lease_expires_at TEXT,
 last_error TEXT,
 created_at TEXT NOT NULL,
 processed_at TEXT,
 UNIQUE(audit_event_id,workflow_version_id),
 CHECK((claimed_by IS NULL) = (lease_expires_at IS NULL))
);
CREATE INDEX IF NOT EXISTS ix_automation_event_outbox_ready
 ON automation_event_outbox(status,available_at,created_at);
CREATE INDEX IF NOT EXISTS ix_automation_event_outbox_lease
 ON automation_event_outbox(status,lease_expires_at);
