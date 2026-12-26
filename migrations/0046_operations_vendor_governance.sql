-- Vendor service records and human-entered review history linked to existing contacts.
CREATE TABLE IF NOT EXISTS vendor_profiles (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  contact_id TEXT NOT NULL UNIQUE REFERENCES contacts(id) ON DELETE CASCADE,
  service_category TEXT NOT NULL CHECK(length(trim(service_category)) BETWEEN 2 AND 120),
  criticality TEXT NOT NULL DEFAULT 'medium'
    CHECK(criticality IN ('low','medium','high','critical')),
  status TEXT NOT NULL DEFAULT 'onboarding'
    CHECK(status IN ('onboarding','active','under_review','inactive')),
  data_access TEXT NOT NULL DEFAULT 'none'
    CHECK(data_access IN ('none','internal','confidential','restricted')),
  contract_start_date TEXT,
  contract_end_date TEXT,
  renewal_date TEXT,
  owner_user_id TEXT REFERENCES users(id),
  notes TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_vendor_profiles_workspace
  ON vendor_profiles(workspace_id,status,criticality,renewal_date);

CREATE TABLE IF NOT EXISTS vendor_reviews (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  vendor_id TEXT NOT NULL REFERENCES vendor_profiles(id) ON DELETE CASCADE,
  review_type TEXT NOT NULL CHECK(review_type IN ('onboarding','quarterly','renewal','incident')),
  outcome TEXT NOT NULL CHECK(outcome IN ('approved','conditional','blocked')),
  quality_rating INTEGER CHECK(quality_rating IS NULL OR quality_rating BETWEEN 1 AND 5),
  security_review_status TEXT NOT NULL DEFAULT 'not_applicable'
    CHECK(security_review_status IN ('not_applicable','pending','complete','follow_up_required')),
  findings TEXT NOT NULL DEFAULT '',
  remediation TEXT NOT NULL DEFAULT '',
  next_review_date TEXT,
  reviewer_id TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_vendor_reviews_workspace
  ON vendor_reviews(workspace_id,vendor_id,created_at DESC);
