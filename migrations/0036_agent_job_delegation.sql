-- Bounded parent/child delegation for the persistent AI Workforce.
ALTER TABLE agent_jobs ADD COLUMN delegation_depth INTEGER NOT NULL DEFAULT 0 CHECK(delegation_depth BETWEEN 0 AND 3);
ALTER TABLE agent_jobs ADD COLUMN waiting_for_children INTEGER NOT NULL DEFAULT 0 CHECK(waiting_for_children IN (0,1));
CREATE TABLE IF NOT EXISTS agent_job_children (
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  parent_job_id TEXT NOT NULL REFERENCES agent_jobs(id) ON DELETE CASCADE,
  child_job_id TEXT NOT NULL UNIQUE REFERENCES agent_jobs(id) ON DELETE CASCADE,
  required INTEGER NOT NULL DEFAULT 1 CHECK(required IN (0,1)),
  delegated_by TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL,
  PRIMARY KEY(parent_job_id, child_job_id),
  CHECK(parent_job_id <> child_job_id)
);
CREATE INDEX IF NOT EXISTS ix_agent_job_children_parent ON agent_job_children(workspace_id,parent_job_id,required);
CREATE INDEX IF NOT EXISTS ix_agent_job_children_child ON agent_job_children(workspace_id,child_job_id);
