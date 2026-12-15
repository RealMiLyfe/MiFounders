-- Queue retry policy and recovery metadata. Existing statuses remain stable;
-- queued jobs with a future available_at are delayed until their retry window.
ALTER TABLE agent_jobs ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 3 CHECK(max_attempts BETWEEN 1 AND 10);
ALTER TABLE agent_jobs ADD COLUMN available_at TEXT;
ALTER TABLE agent_jobs ADD COLUMN dead_lettered_at TEXT;
ALTER TABLE agent_jobs ADD COLUMN last_error_code TEXT;
UPDATE agent_jobs SET available_at=created_at WHERE status='queued';
CREATE INDEX IF NOT EXISTS ix_agent_jobs_ready_queue ON agent_jobs(status,available_at,created_at);
