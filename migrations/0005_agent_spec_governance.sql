-- Workspace-scoped versioned agent role specifications. Requested scopes are configuration only, never runtime grants.
CREATE TABLE IF NOT EXISTS agent_specifications (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    owner_id TEXT NOT NULL REFERENCES users(id),
    name TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('draft','in_review','changes_requested','approved','published','deprecated')),
    current_version INTEGER NOT NULL,
    published_version INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_specs_workspace ON agent_specifications(workspace_id,status,updated_at);
CREATE TABLE IF NOT EXISTS agent_spec_versions (
    id TEXT PRIMARY KEY,
    specification_id TEXT NOT NULL REFERENCES agent_specifications(id),
    version INTEGER NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('draft','in_review','changes_requested','approved','published','superseded','deprecated')),
    role_definition TEXT NOT NULL,
    mission TEXT NOT NULL,
    instructions_json TEXT NOT NULL DEFAULT '[]',
    model_selection TEXT,
    requested_capabilities_json TEXT NOT NULL DEFAULT '[]',
    allowed_data_scopes_json TEXT NOT NULL DEFAULT '[]',
    proposed_actions_json TEXT NOT NULL DEFAULT '[]',
    human_approval_actions_json TEXT NOT NULL DEFAULT '[]',
    author_id TEXT NOT NULL REFERENCES users(id),
    reviewer_id TEXT REFERENCES users(id),
    review_notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    published_at TEXT,
    UNIQUE(specification_id,version)
);
CREATE INDEX IF NOT EXISTS idx_agent_spec_versions ON agent_spec_versions(specification_id,version);
ALTER TABLE agents ADD COLUMN custom_specification_id TEXT REFERENCES agent_specifications(id);
ALTER TABLE agents ADD COLUMN custom_spec_version_id TEXT REFERENCES agent_spec_versions(id);