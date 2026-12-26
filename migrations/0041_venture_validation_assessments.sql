-- Structured, workspace-scoped venture validation linked to existing business records.
CREATE TABLE IF NOT EXISTS venture_assessments (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    business_id TEXT NOT NULL UNIQUE REFERENCES businesses(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'Opportunity validation' CHECK(length(trim(title)) BETWEEN 2 AND 160),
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

-- Experiments and stage gates extend the same validation record without creating
-- a second approval or business-stage system.
CREATE TABLE IF NOT EXISTS venture_experiments (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    assessment_id TEXT NOT NULL REFERENCES venture_assessments(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 2 AND 160),
    hypothesis TEXT NOT NULL DEFAULT '',
    method TEXT NOT NULL DEFAULT '',
    success_criteria TEXT NOT NULL DEFAULT '',
    result_notes TEXT NOT NULL DEFAULT '',
    outcome TEXT NOT NULL DEFAULT 'planned'
      CHECK(outcome IN ('planned','in_progress','validated','invalidated','inconclusive')),
    owner_user_id TEXT REFERENCES users(id),
    due_date TEXT,
    created_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_venture_experiments_assessment
    ON venture_experiments(assessment_id,outcome,due_date);

CREATE TABLE IF NOT EXISTS venture_stage_gate_requests (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    assessment_id TEXT NOT NULL REFERENCES venture_assessments(id) ON DELETE CASCADE,
    approval_id TEXT NOT NULL UNIQUE REFERENCES approvals(id),
    current_business_stage TEXT NOT NULL,
    proposed_business_stage TEXT NOT NULL
      CHECK(proposed_business_stage IN ('validating','building','launched','paused')),
    rationale TEXT NOT NULL,
    requested_by TEXT NOT NULL REFERENCES users(id),
    status TEXT NOT NULL DEFAULT 'pending'
      CHECK(status IN ('pending','approved','rejected')),
    reviewed_by TEXT REFERENCES users(id),
    reviewed_at TEXT,
    created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_venture_stage_gate_pending
    ON venture_stage_gate_requests(assessment_id) WHERE status='pending';
CREATE INDEX IF NOT EXISTS idx_venture_stage_gate_workspace
    ON venture_stage_gate_requests(workspace_id,created_at);
