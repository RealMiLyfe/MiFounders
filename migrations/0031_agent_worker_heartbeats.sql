-- Worker process liveness and bounded execution counters; no job payload or tenant content is exposed.
CREATE TABLE IF NOT EXISTS agent_worker_heartbeats (
 worker_id TEXT PRIMARY KEY,
 status TEXT NOT NULL CHECK(status IN ('idle','busy','stopped')),
 started_at TEXT NOT NULL,
 last_seen_at TEXT NOT NULL,
 current_job_id TEXT REFERENCES agent_jobs(id) ON DELETE SET NULL,
 jobs_completed INTEGER NOT NULL DEFAULT 0 CHECK(jobs_completed>=0),
 jobs_failed INTEGER NOT NULL DEFAULT 0 CHECK(jobs_failed>=0),
 last_error_code TEXT,
 updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_agent_worker_heartbeats_seen
 ON agent_worker_heartbeats(status,last_seen_at);
