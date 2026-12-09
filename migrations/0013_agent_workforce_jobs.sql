-- Durable AI Workforce jobs, approval decisions, leases, and append-only events.
CREATE TABLE IF NOT EXISTS agent_jobs (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 agent_id TEXT NOT NULL, agent_version TEXT NOT NULL, capability_id TEXT NOT NULL,
 action TEXT NOT NULL, data_scope TEXT NOT NULL,
 requested_by TEXT NOT NULL REFERENCES users(id),
 payload_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('awaiting_approval','queued','running','succeeded','failed','cancelled')),
 approval_required INTEGER NOT NULL DEFAULT 0,
 reviewer_id TEXT REFERENCES users(id),
 approval_decision TEXT CHECK(approval_decision IS NULL OR approval_decision IN ('approve','reject')),
 approval_notes TEXT NOT NULL DEFAULT '', approved_at TEXT,
 lease_worker_id TEXT, lease_expires_at TEXT,
 attempt INTEGER NOT NULL DEFAULT 0 CHECK(attempt >= 0),
 result_json TEXT, error_code TEXT, idempotency_key TEXT,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 CHECK((lease_worker_id IS NULL) = (lease_expires_at IS NULL)),
 CHECK(status <> 'running' OR lease_worker_id IS NOT NULL)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_jobs_workspace_idempotency ON agent_jobs(workspace_id,idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_agent_jobs_workspace_status_created ON agent_jobs(workspace_id,status,created_at);
CREATE INDEX IF NOT EXISTS ix_agent_jobs_expired_leases ON agent_jobs(status,lease_expires_at) WHERE status='running';
CREATE TABLE IF NOT EXISTS agent_job_events (
 id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 job_id TEXT NOT NULL REFERENCES agent_jobs(id) ON DELETE CASCADE,
 actor_id TEXT, event_type TEXT NOT NULL, details_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_agent_job_events_job_created ON agent_job_events(job_id,created_at);
