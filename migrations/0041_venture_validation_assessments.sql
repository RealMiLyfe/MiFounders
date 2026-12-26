-- Structured, workspace-scoped venture validation linked to existing business records.
CREATE TABLE IF NOT EXISTS venture_assessments (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    business_id TEXT NOT NULL UNIQUE REFERENCES businesses(id) ON DELETE CASCADE,
    customer_problem TEXT NOT NULL DEFAULT '',
    target_customer TEXT NOT NULL DEFAULT '',
    proposed_solution TEXT NOT NULL DEFAULT '',
    value_proposition TEXT NOT NULL DEFAULT '',
    alternatives TEXT NOT NULL DEFAULT '',
    evidence_summary TEXT NOT NULL DEFAULT '',
    assumptions TEXT NOT NULL DEFAULT '',
    risks TEXT NOT NULL DEFAULT '',
    experiment TEXT NOT NULL DEFAULT '',
    success_metric TEXT NOT NULL DEFAULT '',
    decision TEXT NOT NULL DEFAULT 'explore' CHECK(decision IN ('explore','validate','build','hold','stop')),
    created_by TEXT NOT NULL REFERENCES users(id),
    updated_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_venture_assessments_workspace_updated
    ON venture_assessments(workspace_id, updated_at);
