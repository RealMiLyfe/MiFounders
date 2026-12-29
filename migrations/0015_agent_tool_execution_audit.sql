-- Idempotent tool execution receipts and hash-linked job event history.
ALTER TABLE agent_job_events ADD COLUMN previous_hash TEXT NOT NULL DEFAULT '';
ALTER TABLE agent_job_events ADD COLUMN event_hash TEXT NOT NULL DEFAULT ''; 
ALTER TABLE agent_job_events ADD COLUMN event_seq INTEGER NOT NULL DEFAULT 0;
CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_job_events_job_seq ON agent_job_events(job_id,event_seq) WHERE event_seq>0;
CREATE TABLE IF NOT EXISTS agent_tool_executions (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 job_id TEXT NOT NULL UNIQUE REFERENCES agent_jobs(id) ON DELETE CASCADE,
 tool_name TEXT NOT NULL,
 tool_version TEXT NOT NULL,
 result_json TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_agent_tool_executions_workspace_created ON agent_tool_executions(workspace_id,created_at);
