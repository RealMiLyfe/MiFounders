-- Explicit workspace legal holds suspend all ephemeral retention for the held workspace.
CREATE TABLE IF NOT EXISTS workspace_retention_holds (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
  reason TEXT NOT NULL,
  reference TEXT,
  created_by TEXT NOT NULL,
  starts_at TEXT NOT NULL,
  ends_at TEXT,
  released_at TEXT,
  released_by TEXT,
  created_at TEXT NOT NULL,
  CHECK(ends_at IS NULL OR ends_at > starts_at),
  CHECK((released_at IS NULL AND released_by IS NULL) OR
        (released_at IS NOT NULL AND released_by IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_workspace_retention_holds_active
  ON workspace_retention_holds(workspace_id,released_at,starts_at,ends_at);
