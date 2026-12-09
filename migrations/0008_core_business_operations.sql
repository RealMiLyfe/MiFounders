-- First useful, tenant-scoped sales and venture records. All financial values are optional and manually entered.
ALTER TABLE businesses ADD COLUMN description TEXT NOT NULL DEFAULT '';
ALTER TABLE businesses ADD COLUMN objective TEXT NOT NULL DEFAULT '';
ALTER TABLE businesses ADD COLUMN owner_user_id TEXT REFERENCES users(id);
ALTER TABLE businesses ADD COLUMN target_date TEXT;
ALTER TABLE businesses ADD COLUMN updated_at TEXT;
ALTER TABLE tasks ADD COLUMN due_date TEXT;
ALTER TABLE tasks ADD COLUMN assigned_to TEXT REFERENCES users(id);

CREATE TABLE IF NOT EXISTS contacts (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    name TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '',
    role_title TEXT NOT NULL DEFAULT '',
    relationship TEXT NOT NULL DEFAULT 'lead' CHECK(relationship IN ('lead','customer','partner','other')),
    notes TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_contacts_workspace_name ON contacts(workspace_id,name);

CREATE TABLE IF NOT EXISTS opportunities (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    contact_id TEXT REFERENCES contacts(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    stage TEXT NOT NULL DEFAULT 'qualification' CHECK(stage IN ('qualification','proposal','negotiation','won','lost')),
    estimated_value_cents INTEGER CHECK(estimated_value_cents IS NULL OR estimated_value_cents >= 0),
    currency TEXT NOT NULL DEFAULT 'USD' CHECK(length(currency)=3),
    expected_close_date TEXT,
    notes TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_opportunities_workspace_stage ON opportunities(workspace_id,stage,updated_at);