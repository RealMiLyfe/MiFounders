-- Expiring, source-attributed credit lots. Existing pooled balances are migrated to a non-expiring legacy lot.
CREATE TABLE IF NOT EXISTS ai_credit_lots (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT NOT NULL REFERENCES users(id),
 source_type TEXT NOT NULL CHECK(source_type IN ('purchase','subscription_allowance','manual','legacy')),
 source_id TEXT NOT NULL,
 granted_units INTEGER NOT NULL CHECK(granted_units>0),
 remaining_units INTEGER NOT NULL CHECK(remaining_units>=0 AND remaining_units<=granted_units),
 expires_at TEXT,
 created_at TEXT NOT NULL,
 UNIQUE(workspace_id,user_id,source_type,source_id)
);
CREATE INDEX IF NOT EXISTS ix_ai_credit_lots_available
 ON ai_credit_lots(workspace_id,user_id,expires_at,created_at);

CREATE TABLE IF NOT EXISTS ai_credit_reservation_lot_allocations (
 id TEXT PRIMARY KEY,
 reservation_id TEXT NOT NULL REFERENCES ai_credit_reservations(id),
 lot_id TEXT NOT NULL REFERENCES ai_credit_lots(id),
 allocated_units INTEGER NOT NULL CHECK(allocated_units>0),
 allocation_order INTEGER NOT NULL CHECK(allocation_order>=0),
 captured_units INTEGER NOT NULL DEFAULT 0 CHECK(captured_units>=0),
 released_units INTEGER NOT NULL DEFAULT 0 CHECK(released_units>=0),
 created_at TEXT NOT NULL,
 UNIQUE(reservation_id,lot_id),
 UNIQUE(reservation_id,allocation_order),
 CHECK(captured_units+released_units<=allocated_units)
);
CREATE INDEX IF NOT EXISTS ix_ai_credit_allocations_reservation
 ON ai_credit_reservation_lot_allocations(reservation_id,created_at);

CREATE TABLE IF NOT EXISTS ai_credit_lot_events (
 id TEXT PRIMARY KEY,
 lot_id TEXT NOT NULL REFERENCES ai_credit_lots(id),
 workspace_id TEXT NOT NULL REFERENCES workspaces(id),
 user_id TEXT NOT NULL REFERENCES users(id),
 event_type TEXT NOT NULL CHECK(event_type IN ('grant','reserve','capture','release','expire','refund_reversal')),
 units INTEGER NOT NULL CHECK(units>0),
 balance_after INTEGER NOT NULL CHECK(balance_after>=0),
 source_id TEXT NOT NULL,
 idempotency_key TEXT NOT NULL,
 created_at TEXT NOT NULL,
 UNIQUE(workspace_id,user_id,idempotency_key)
);

-- Preserve the current available balance without inventing a source attribution.
INSERT INTO ai_credit_lots(id,workspace_id,user_id,source_type,source_id,granted_units,remaining_units,expires_at,created_at)
SELECT 'legacy-credit-' || id,workspace_id,user_id,'legacy','migration-0028:' || id,balance_units,balance_units,NULL,updated_at
FROM ai_credit_accounts a
WHERE balance_units>0
  AND NOT EXISTS (SELECT 1 FROM ai_credit_lots l WHERE l.workspace_id=a.workspace_id AND l.user_id=a.user_id);
