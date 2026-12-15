-- Auditable mapping of account-level Whop withdrawals back to workspace payment receipts.
-- Allocations are operator-entered only after the bank deposit is matched; they never
-- infer workspace ownership from an aggregate withdrawal.
CREATE TABLE IF NOT EXISTS billing_payout_allocations (
 id TEXT PRIMARY KEY,
 whop_payout_id TEXT NOT NULL REFERENCES billing_payouts(whop_payout_id),
 order_id TEXT NOT NULL REFERENCES billing_orders(id),
 workspace_id TEXT NOT NULL REFERENCES workspaces(id),
 gross_amount_minor INTEGER NOT NULL CHECK(gross_amount_minor>0),
 fee_minor INTEGER NOT NULL DEFAULT 0 CHECK(fee_minor>=0),
 markup_fee_minor INTEGER NOT NULL DEFAULT 0 CHECK(markup_fee_minor>=0),
 net_amount_minor INTEGER NOT NULL CHECK(net_amount_minor>=0),
 journal_entry_id TEXT NOT NULL UNIQUE REFERENCES finance_journal_entries(id),
 created_at TEXT NOT NULL,
 UNIQUE(whop_payout_id,order_id)
);
CREATE INDEX IF NOT EXISTS ix_billing_payout_allocations_workspace ON billing_payout_allocations(workspace_id,created_at);
CREATE INDEX IF NOT EXISTS ix_billing_payout_allocations_order ON billing_payout_allocations(order_id);
ALTER TABLE billing_payouts ADD COLUMN allocated_at TEXT;
ALTER TABLE billing_payouts ADD COLUMN allocated_gross_minor INTEGER NOT NULL DEFAULT 0 CHECK(allocated_gross_minor>=0);
