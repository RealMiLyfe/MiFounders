-- Singleton lease for cross-worker daily ephemeral retention maintenance.
CREATE TABLE IF NOT EXISTS maintenance_leases (
  lease_key TEXT PRIMARY KEY,
  lease_expires_at TEXT,
  last_completed_at TEXT,
  updated_at TEXT NOT NULL
);
