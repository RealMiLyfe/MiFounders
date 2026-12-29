-- Versioned, model-specific privacy and cost-attribution approval evidence.
-- An operator attests that the linked terms and provider documentation were reviewed.
CREATE TABLE IF NOT EXISTS ai_model_privacy_approvals (
 id TEXT PRIMARY KEY,
 model_id TEXT NOT NULL REFERENCES model_catalog(id) ON DELETE RESTRICT,
 status TEXT NOT NULL CHECK(status IN ('approved','revoked')),
 terms_url TEXT NOT NULL,
 terms_version TEXT NOT NULL,
 retention_policy TEXT NOT NULL,
 residency_region TEXT NOT NULL,
 training_use TEXT NOT NULL CHECK(training_use IN ('no_training','training_opt_in')),
 subprocessors_reviewed INTEGER NOT NULL CHECK(subprocessors_reviewed IN (0,1)),
 attribution_method TEXT NOT NULL CHECK(attribution_method='provider_usage'),
 attribution_evidence_ref TEXT NOT NULL,
 approved_by TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
 approved_at TEXT NOT NULL,
 revoked_by TEXT REFERENCES users(id) ON DELETE RESTRICT,
 revoked_at TEXT,
 created_at TEXT NOT NULL,
 CHECK((status='approved' AND revoked_at IS NULL AND revoked_by IS NULL) OR
       (status='revoked' AND revoked_at IS NOT NULL AND revoked_by IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_ai_model_privacy_approvals_current
 ON ai_model_privacy_approvals(model_id,status,approved_at);
