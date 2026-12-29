-- Store only keyed fingerprints; raw client IP addresses and email addresses are not written here.
CREATE TABLE IF NOT EXISTS auth_rate_limits (
    fingerprint TEXT PRIMARY KEY,
    window_start TEXT NOT NULL,
    attempts INTEGER NOT NULL,
    blocked_until TEXT
);
CREATE INDEX IF NOT EXISTS idx_auth_rate_limits_blocked ON auth_rate_limits(blocked_until);