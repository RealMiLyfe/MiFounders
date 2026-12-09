-- Minimal per-user/workspace daily request counters. No prompts, responses, or provider secrets are stored here.
CREATE TABLE IF NOT EXISTS ai_planning_usage (
    user_id TEXT NOT NULL REFERENCES users(id),
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    utc_day TEXT NOT NULL,
    request_count INTEGER NOT NULL CHECK(request_count >= 0),
    updated_at TEXT NOT NULL,
    PRIMARY KEY(user_id,workspace_id,utc_day)
);
CREATE INDEX IF NOT EXISTS idx_ai_planning_usage_day ON ai_planning_usage(utc_day,workspace_id);