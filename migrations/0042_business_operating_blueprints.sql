-- A practical operating blueprint attached to an existing business record.
CREATE TABLE IF NOT EXISTS business_blueprints (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    business_id TEXT NOT NULL UNIQUE REFERENCES businesses(id) ON DELETE CASCADE,
    customer_segments TEXT NOT NULL DEFAULT '',
    channels TEXT NOT NULL DEFAULT '',
    revenue_model TEXT NOT NULL DEFAULT '',
    cost_drivers TEXT NOT NULL DEFAULT '',
    key_activities TEXT NOT NULL DEFAULT '',
    key_resources TEXT NOT NULL DEFAULT '',
    delivery_model TEXT NOT NULL DEFAULT '',
    dependencies TEXT NOT NULL DEFAULT '',
    operating_objectives TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL REFERENCES users(id),
    updated_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_business_blueprints_workspace_updated
    ON business_blueprints(workspace_id, updated_at);
