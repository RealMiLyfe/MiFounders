-- Whop checkout, subscription entitlements, AI credit grants, and ledger source links.
CREATE TABLE IF NOT EXISTS billing_orders (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT NOT NULL REFERENCES users(id),
 venture_id TEXT REFERENCES businesses(id) ON DELETE SET NULL,
 order_type TEXT NOT NULL CHECK(order_type IN ('subscription','ai_credits','service')),
 product_key TEXT NOT NULL,
 currency TEXT NOT NULL DEFAULT 'USD' CHECK(length(currency)=3),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>=0),
 credit_units INTEGER NOT NULL DEFAULT 0 CHECK(credit_units>=0),
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','checkout_created','requires_action','paid','failed','refunded','disputed','checkout_failed','reconciliation_required')),
 whop_checkout_id TEXT,
 whop_purchase_url TEXT,
 failure_code TEXT,
 whop_payment_id TEXT UNIQUE,
 whop_membership_id TEXT,
 idempotency_key TEXT NOT NULL,
 metadata_json TEXT NOT NULL DEFAULT '{}',
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 UNIQUE(workspace_id,idempotency_key)
);
CREATE INDEX IF NOT EXISTS ix_billing_orders_workspace_created ON billing_orders(workspace_id,created_at);
CREATE TABLE IF NOT EXISTS billing_subscriptions (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT NOT NULL REFERENCES users(id),
 venture_id TEXT REFERENCES businesses(id) ON DELETE SET NULL,
 membership_id TEXT NOT NULL UNIQUE,
 product_key TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('active','trialing','past_due','cancelled','expired','disputed','unknown')),
 current_period_start TEXT,
 current_period_end TEXT,
 updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_billing_subscriptions_workspace ON billing_subscriptions(workspace_id,status);
CREATE TABLE IF NOT EXISTS billing_entitlements (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT NOT NULL REFERENCES users(id),
 product_key TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('active','inactive','suspended')),
 source_membership_id TEXT,
 starts_at TEXT NOT NULL,
 ends_at TEXT,
 updated_at TEXT NOT NULL,
 UNIQUE(workspace_id,user_id,product_key,source_membership_id)
);
CREATE TABLE IF NOT EXISTS ai_credit_accounts (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT NOT NULL REFERENCES users(id),
 balance_units INTEGER NOT NULL DEFAULT 0 CHECK(balance_units>=0),
 updated_at TEXT NOT NULL,
 UNIQUE(workspace_id,user_id)
);
CREATE TABLE IF NOT EXISTS ai_credit_events (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT NOT NULL REFERENCES users(id),
 event_type TEXT NOT NULL CHECK(event_type IN ('purchase_grant','refund_reversal','usage_capture','manual_adjustment')),
 units INTEGER NOT NULL CHECK(units>0),
 balance_after INTEGER NOT NULL CHECK(balance_after>=0),
 order_id TEXT REFERENCES billing_orders(id),
 idempotency_key TEXT NOT NULL,
 created_at TEXT NOT NULL,
 UNIQUE(workspace_id,user_id,idempotency_key)
);
CREATE TABLE IF NOT EXISTS billing_refunds (
 id TEXT PRIMARY KEY,
 provider_refund_id TEXT NOT NULL UNIQUE,
 order_id TEXT NOT NULL REFERENCES billing_orders(id),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>=0),
 currency TEXT NOT NULL,
 status TEXT NOT NULL,
 created_at TEXT NOT NULL
);


-- Account-level Whop payouts are tracked separately because they aggregate multiple workspace payments.
-- They are not posted to a workspace ledger until their component payments can be allocated.
CREATE TABLE IF NOT EXISTS billing_payouts (
 id TEXT PRIMARY KEY,
 whop_payout_id TEXT NOT NULL UNIQUE,
 amount_minor INTEGER,
 currency TEXT NOT NULL DEFAULT 'USD',
 status TEXT NOT NULL,
 reconciliation_status TEXT NOT NULL DEFAULT 'pending' CHECK(reconciliation_status IN ('pending','awaiting_bank_match','matched','mismatch','reconciliation_required')),
 bank_reference TEXT,
 bank_amount_minor INTEGER,
 bank_currency TEXT,
 reconciled_by TEXT,
 reconciled_at TEXT,
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
