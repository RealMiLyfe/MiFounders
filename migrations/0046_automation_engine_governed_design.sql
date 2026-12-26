-- Versioned, workspace-scoped automation definitions and preview-only run history.
CREATE TABLE IF NOT EXISTS automation_workflows (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 2 AND 160),
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft'
    CHECK(status IN ('draft','in_review','approved','changes_requested','archived')),
  current_version INTEGER NOT NULL DEFAULT 1,
  created_by TEXT NOT NULL REFERENCES users(id),
  updated_by TEXT NOT NULL REFERENCES users(id),
  submitted_by TEXT REFERENCES users(id),
  submitted_at TEXT,
  reviewed_by TEXT REFERENCES users(id),
  reviewed_at TEXT,
  review_notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK((reviewed_by IS NULL AND reviewed_at IS NULL) OR
        (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_automation_workflows_workspace
  ON automation_workflows(workspace_id,status,updated_at DESC);

CREATE TABLE IF NOT EXISTS automation_workflow_versions (
  id TEXT PRIMARY KEY,
  workflow_id TEXT NOT NULL REFERENCES automation_workflows(id) ON DELETE CASCADE,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  version INTEGER NOT NULL,
  spec_json TEXT NOT NULL,
  spec_sha256 TEXT NOT NULL CHECK(length(spec_sha256)=64),
  state TEXT NOT NULL DEFAULT 'draft'
    CHECK(state IN ('draft','in_review','approved','changes_requested')),
  approval_id TEXT REFERENCES approvals(id),
  created_by TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL,
  reviewed_by TEXT REFERENCES users(id),
  reviewed_at TEXT,
  review_notes TEXT NOT NULL DEFAULT '',
  UNIQUE(workflow_id,version),
  CHECK((reviewed_by IS NULL AND reviewed_at IS NULL) OR
        (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_automation_versions_workspace
  ON automation_workflow_versions(workspace_id,workflow_id,version DESC);

CREATE TABLE IF NOT EXISTS automation_workflow_runs (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  workflow_id TEXT NOT NULL REFERENCES automation_workflows(id) ON DELETE CASCADE,
  version INTEGER NOT NULL,
  sample_event_json TEXT NOT NULL,
  matched INTEGER NOT NULL CHECK(matched IN (0,1)),
  action_plan_json TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64),
  state TEXT NOT NULL DEFAULT 'previewed' CHECK(state IN ('previewed','cancelled')),
  requested_by TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL,
  cancelled_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_automation_runs_workspace
  ON automation_workflow_runs(workspace_id,created_at DESC);
