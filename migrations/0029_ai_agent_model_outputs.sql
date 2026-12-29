-- Durable, idempotent output receipt for metered agent model execution.
CREATE TABLE IF NOT EXISTS ai_agent_model_outputs (
 id TEXT PRIMARY KEY,
 job_id TEXT NOT NULL UNIQUE REFERENCES agent_jobs(id) ON DELETE CASCADE,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 request_id TEXT NOT NULL UNIQUE REFERENCES ai_model_requests(id),
 output_json TEXT,
 output_sha256 TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('succeeded','invalid')),
 error_code TEXT,
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_ai_agent_model_outputs_workspace ON ai_agent_model_outputs(workspace_id,created_at);
