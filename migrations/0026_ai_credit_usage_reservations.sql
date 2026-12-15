-- Provider-cost-denominated prepaid AI credit reservations.
-- One credit unit equals one micro-USD; balances are not cash or transferable value.
CREATE TABLE IF NOT EXISTS ai_credit_reservations (
 id TEXT PRIMARY KEY,
 request_id TEXT NOT NULL UNIQUE REFERENCES ai_model_requests(id) ON DELETE CASCADE,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT NOT NULL REFERENCES users(id),
 reserved_micro_usd INTEGER NOT NULL CHECK(reserved_micro_usd>=0),
 captured_micro_usd INTEGER NOT NULL DEFAULT 0 CHECK(captured_micro_usd>=0),
 released_micro_usd INTEGER NOT NULL DEFAULT 0 CHECK(released_micro_usd>=0),
 status TEXT NOT NULL CHECK(status IN ('reserved','captured','unreconciled')),
 created_at TEXT NOT NULL,
 settled_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_ai_credit_reservations_workspace ON ai_credit_reservations(workspace_id,created_at);
CREATE TABLE IF NOT EXISTS ai_credit_reservation_events (
 id TEXT PRIMARY KEY,
 reservation_id TEXT NOT NULL REFERENCES ai_credit_reservations(id),
 request_id TEXT NOT NULL REFERENCES ai_model_requests(id),
 workspace_id TEXT NOT NULL REFERENCES workspaces(id),
 user_id TEXT NOT NULL REFERENCES users(id),
 event_type TEXT NOT NULL CHECK(event_type IN ('reserved','captured','released','held')),
 units_micro_usd INTEGER NOT NULL CHECK(units_micro_usd>=0),
 available_balance_after_micro_usd INTEGER NOT NULL CHECK(available_balance_after_micro_usd>=0),
 created_at TEXT NOT NULL,
 UNIQUE(request_id,event_type)
);
CREATE INDEX IF NOT EXISTS ix_ai_credit_reservation_events_workspace ON ai_credit_reservation_events(workspace_id,created_at);
