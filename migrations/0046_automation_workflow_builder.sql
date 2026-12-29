-- Declarative, versioned automation definitions and approval-gated run records.
-- This layer stores plans only; it does not dispatch workers or perform side effects.
CREATE TABLE IF NOT EXISTS automation_workflows (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 name TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL CHECK(status IN ('draft','published','archived')),
 current_version INTEGER NOT NULL DEFAULT 1 CHECK(current_version >= 1),
 next_trigger_at TEXT,
 last_triggered_at TEXT,
 created_by TEXT NOT NULL REFERENCES users(id),
 updated_by TEXT NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 UNIQUE(workspace_id,name)
);
CREATE INDEX IF NOT EXISTS ix_automation_workflows_workspace ON automation_workflows(workspace_id,status,updated_at);
CREATE TABLE IF NOT EXISTS automation_workflow_versions (
 id TEXT PRIMARY KEY,
 workflow_id TEXT NOT NULL REFERENCES automation_workflows(id) ON DELETE CASCADE,
 version INTEGER NOT NULL CHECK(version >= 1),
 trigger_type TEXT NOT NULL CHECK(trigger_type IN ('manual','event','schedule')),
 trigger_config_json TEXT NOT NULL DEFAULT '{}',
 conditions_json TEXT NOT NULL DEFAULT '[]',
 actions_json TEXT NOT NULL,
 approval_policy TEXT NOT NULL CHECK(approval_policy='always'),
 content_sha256 TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('draft','published','superseded')),
 author_id TEXT NOT NULL REFERENCES users(id),
 published_at TEXT,
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 UNIQUE(workflow_id,version)
);
CREATE INDEX IF NOT EXISTS ix_automation_versions_workflow ON automation_workflow_versions(workflow_id,version DESC);
CREATE TABLE IF NOT EXISTS automation_workflow_runs (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 workflow_id TEXT NOT NULL REFERENCES automation_workflows(id),
 workflow_version_id TEXT NOT NULL REFERENCES automation_workflow_versions(id),
 requested_by TEXT NOT NULL REFERENCES users(id),
 status TEXT NOT NULL CHECK(status IN ('awaiting_approval','approved_not_executed','rejected','skipped_condition','cancelled')),
 inputs_json TEXT NOT NULL,
 snapshot_json TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL,
 idempotency_key TEXT,
 reviewer_id TEXT REFERENCES users(id),
 review_notes TEXT NOT NULL DEFAULT '',
 reviewed_at TEXT,
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 UNIQUE(workspace_id,idempotency_key)
);
CREATE INDEX IF NOT EXISTS ix_automation_runs_workspace ON automation_workflow_runs(workspace_id,created_at DESC);
CREATE INDEX IF NOT EXISTS ix_automation_runs_status ON automation_workflow_runs(workspace_id,status,created_at DESC);
