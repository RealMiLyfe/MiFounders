-- Workspace-scoped evidence register with provenance, independent review and an append-only hash-chained decision trail.
ALTER TABLE venture_stage_gate_requests
    ADD COLUMN IF NOT EXISTS evidence_ids_json TEXT NOT NULL DEFAULT '[]';

CREATE TABLE IF NOT EXISTS venture_evidence (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    assessment_id TEXT NOT NULL REFERENCES venture_assessments(id) ON DELETE CASCADE,
    experiment_id TEXT REFERENCES venture_experiments(id) ON DELETE SET NULL,
    title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 2 AND 180),
    evidence_type TEXT NOT NULL CHECK(evidence_type IN (
        'customer_interview','survey','prototype_test','market_research',
        'usage_analytics','financial_record','regulatory','other'
    )),
    source_name TEXT NOT NULL CHECK(length(trim(source_name)) BETWEEN 2 AND 160),
    source_reference TEXT NOT NULL DEFAULT '',
    source_url TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL CHECK(length(trim(summary)) BETWEEN 5 AND 4000),
    observed_at TEXT,
    checksum_sha256 TEXT CHECK(checksum_sha256 IS NULL OR length(checksum_sha256)=64),
    provenance_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'draft'
      CHECK(status IN ('draft','pending_review','accepted','rejected','changes_requested')),
    review_notes TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL REFERENCES users(id),
    updated_by TEXT NOT NULL REFERENCES users(id),
    submitted_by TEXT REFERENCES users(id),
    submitted_at TEXT,
    reviewed_by TEXT REFERENCES users(id),
    reviewed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_venture_evidence_assessment_status
    ON venture_evidence(workspace_id,assessment_id,status,created_at);
CREATE INDEX IF NOT EXISTS idx_venture_evidence_experiment
    ON venture_evidence(workspace_id,experiment_id,created_at);

CREATE TABLE IF NOT EXISTS venture_evidence_events (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id),
    evidence_id TEXT NOT NULL REFERENCES venture_evidence(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL
      CHECK(event_type IN ('created','updated','submitted','accepted','rejected','changes_requested')),
    from_status TEXT,
    to_status TEXT NOT NULL,
    actor_user_id TEXT NOT NULL REFERENCES users(id),
    reason TEXT NOT NULL DEFAULT '',
    details_json TEXT NOT NULL DEFAULT '{}',
    previous_hash TEXT NOT NULL DEFAULT '',
    event_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_venture_evidence_events_chain
    ON venture_evidence_events(evidence_id,created_at,id);
