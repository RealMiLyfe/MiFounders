-- Workspace-scoped functional teams. Team roles are descriptive and never grant application permissions.
CREATE TABLE IF NOT EXISTS workspace_teams (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 2 AND 100),
  purpose TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  archived_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_workspace_teams_workspace_active
  ON workspace_teams(workspace_id,archived_at,created_at);

CREATE TABLE IF NOT EXISTS workspace_team_members (
  id TEXT PRIMARY KEY,
  team_id TEXT NOT NULL REFERENCES workspace_teams(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  assignment_title TEXT NOT NULL DEFAULT '',
  team_role TEXT NOT NULL DEFAULT 'member' CHECK(team_role IN ('lead','member','observer')),
  responsibilities TEXT NOT NULL DEFAULT '',
  assigned_by TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(team_id,user_id)
);
CREATE INDEX IF NOT EXISTS ix_workspace_team_members_user
  ON workspace_team_members(user_id,team_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_workspace_team_single_lead
  ON workspace_team_members(team_id) WHERE team_role='lead';
