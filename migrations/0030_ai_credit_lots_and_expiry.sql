-- Source-aware AI credit lots support subscription allowances, expiry, reservations, and refund reversals.
CREATE TABLE IF NOT EXISTS ai_credit_lots (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT NOT NULL REFERENCES users(id),
 source_type TEXT NOT NULL CHECK(source_type IN ('purchase','subscription_allowance','manual','legacy')),
 source_id TEXT,
 source_order_id TEXT REFERENCES billing_orders(id) ON DELETE SET NULL,
 source_period_start TEXT,
 idempotency_key TEXT NOT NULL UNIQUE,
 granted_units INTEGER NOT NULL CHECK(granted_units>0),
 remaining_units INTEGER NOT NULL CHECK(remaining_units>=0),
 expires_at TEXT,
 status TEXT NOT NULL CHECK(status IN ('active','expired','revoked')),
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_ai_credit_lots_available ON ai_credit_lots(workspace_id,user_id,status,expires_at,created_at);
CREATE INDEX IF NOT EXISTS ix_ai_credit_lots_source ON ai_credit_lots(workspace_id,user_id,source_type,source_id);
CREATE INDEX IF NOT EXISTS ix_ai_credit_lots_order ON ai_credit_lots(workspace_id,user_id,source_order_id);
CREATE TABLE IF NOT EXISTS ai_credit_reservation_lot_allocations (
 id TEXT PRIMARY KEY,
 reservation_id TEXT NOT NULL REFERENCES ai_credit_reservations(id) ON DELETE CASCADE,
 lot_id TEXT NOT NULL REFERENCES ai_credit_lots(id),
 reserved_units INTEGER NOT NULL CHECK(reserved_units>0),
 consumed_units INTEGER NOT NULL DEFAULT 0 CHECK(consumed_units>=0),
 released_units INTEGER NOT NULL DEFAULT 0 CHECK(released_units>=0),
 created_at TEXT NOT NULL,
 UNIQUE(reservation_id,lot_id)
);
CREATE INDEX IF NOT EXISTS ix_ai_credit_reservation_lot_allocations_reservation ON ai_credit_reservation_lot_allocations(reservation_id);
CREATE TABLE IF NOT EXISTS ai_credit_lot_events (
 id TEXT PRIMARY KEY,
 lot_id TEXT NOT NULL REFERENCES ai_credit_lots(id),
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT NOT NULL REFERENCES users(id),
 event_type TEXT NOT NULL CHECK(event_type IN ('grant','reserve','capture','release','expire','refund_reversal','revoke')),
 units INTEGER NOT NULL CHECK(units>=0),
 idempotency_key TEXT NOT NULL UNIQUE,
 details_json TEXT NOT NULL DEFAULT '{}',
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_ai_credit_lot_events_workspace ON ai_credit_lot_events(workspace_id,user_id,created_at);

-- Preserve pre-lot balances as non-expiring legacy lots. New grants are source-attributed.
INSERT INTO ai_credit_lots(id,workspace_id,user_id,source_type,source_id,source_order_id,source_period_start,idempotency_key,granted_units,remaining_units,expires_at,status,created_at,updated_at)
SELECT 'legacy-credit-lot:' || a.id,a.workspace_id,a.user_id,'legacy',a.id,NULL,NULL,'legacy-account:' || a.id,
       a.balance_units,a.balance_units,NULL,'active',a.updated_at,a.updated_at
FROM ai_credit_accounts a
WHERE a.balance_units>0
AND NOT EXISTS (SELECT 1 FROM ai_credit_lots l WHERE l.idempotency_key='legacy-account:' || a.id);
