-- Sales & Growth pipeline ownership, next steps, follow-ups and activity history.
ALTER TABLE opportunities ADD COLUMN owner_user_id TEXT REFERENCES users(id);
ALTER TABLE opportunities ADD COLUMN next_step TEXT NOT NULL DEFAULT '';
ALTER TABLE opportunities ADD COLUMN follow_up_date TEXT;

CREATE TABLE IF NOT EXISTS opportunity_activities (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  opportunity_id TEXT NOT NULL REFERENCES opportunities(id) ON DELETE CASCADE,
  activity_type TEXT NOT NULL CHECK(activity_type IN ('note','call','meeting','email','follow_up')),
  subject TEXT NOT NULL CHECK(length(trim(subject)) BETWEEN 2 AND 160),
  body TEXT NOT NULL DEFAULT '',
  occurred_at TEXT NOT NULL,
  created_by TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_opportunity_activities_workspace
  ON opportunity_activities(workspace_id,opportunity_id,occurred_at DESC);

CREATE TABLE IF NOT EXISTS opportunity_stage_events (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  opportunity_id TEXT NOT NULL REFERENCES opportunities(id) ON DELETE CASCADE,
  from_stage TEXT,
  to_stage TEXT NOT NULL CHECK(to_stage IN ('qualification','proposal','negotiation','won','lost')),
  changed_by TEXT NOT NULL REFERENCES users(id),
  changed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_opportunity_stage_events_workspace
  ON opportunity_stage_events(workspace_id,opportunity_id,changed_at DESC);
