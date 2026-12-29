-- Bind an approval to the exact SOP version it reviews.
ALTER TABLE approvals ADD COLUMN sop_id TEXT REFERENCES sop_documents(id);
ALTER TABLE approvals ADD COLUMN sop_version INTEGER;
CREATE INDEX IF NOT EXISTS idx_approvals_sop_review
    ON approvals(sop_id,sop_version,action,status);
