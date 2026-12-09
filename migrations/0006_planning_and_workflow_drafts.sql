-- Confirmed planning drafts become durable workflow records, but there is no dispatcher or side-effect executor.
CREATE TABLE IF NOT EXISTS planning_previews (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    requested_by TEXT NOT NULL REFERENCES users(id),
    objective TEXT NOT NULL,
    draft_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('draft','committed','expired')),
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    committed_at TEXT,
    result_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_planning_previews_expiry ON planning_previews(status,expires_at);
CREATE TABLE IF NOT EXISTS workflow_runs (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    created_by TEXT NOT NULL REFERENCES users(id),
    source_preview_id TEXT NOT NULL UNIQUE REFERENCES planning_previews(id),
    idempotency_key TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('planned','cancelled')),
    task_ids_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(workspace_id,idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_workflow_runs_workspace ON workflow_runs(workspace_id,created_at);
-- Bind planning approvals to the exact immutable workflow payload and a finite review window.
ALTER TABLE approvals ADD COLUMN workflow_run_id TEXT REFERENCES workflow_runs(id);
ALTER TABLE approvals ADD COLUMN payload_sha256 TEXT;
ALTER TABLE approvals ADD COLUMN expires_at TEXT;