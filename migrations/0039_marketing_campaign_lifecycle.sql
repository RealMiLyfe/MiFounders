-- Workspace-scoped campaign records and review lifecycle.
CREATE TABLE IF NOT EXISTS marketing_campaigns (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  objective TEXT NOT NULL,
  audience TEXT NOT NULL DEFAULT '',
  channels_json TEXT NOT NULL DEFAULT '[]',
  content_draft TEXT NOT NULL DEFAULT '',
  measurement_plan TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft'
    CHECK(status IN ('draft','in_review','approved','changes_requested','archived')),
  created_by TEXT NOT NULL,
  updated_by TEXT NOT NULL,
  submitted_at TEXT,
  submitted_by TEXT,
  reviewed_by TEXT,
  review_notes TEXT NOT NULL DEFAULT '',
  reviewed_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK((reviewed_by IS NULL AND reviewed_at IS NULL) OR
        (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_marketing_campaigns_workspace_status
  ON marketing_campaigns(workspace_id,status,updated_at);
