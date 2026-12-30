-- Track Whop resolution-center case state separately from payment/dispute ledger events.
CREATE TABLE IF NOT EXISTS billing_resolution_cases (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    order_id TEXT NOT NULL REFERENCES billing_orders(id) ON DELETE CASCADE,
    payment_id TEXT NOT NULL,
    membership_id TEXT,
    outcome TEXT CHECK(outcome IN ('customer_won','merchant_won','withdrawn') OR outcome IS NULL),
    refund TEXT CHECK(refund IN ('none','merchant','platform') OR refund IS NULL),
    status TEXT NOT NULL CHECK(status IN ('awaiting_merchant','awaiting_customer','under_review','closed','unknown')),
    reason TEXT NOT NULL DEFAULT '',
    amount_minor INTEGER CHECK(amount_minor IS NULL OR amount_minor>=0),
    currency TEXT CHECK(currency IS NULL OR length(currency)=3),
    opened_at TEXT,
    closed_at TEXT,
    last_event_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_billing_resolution_cases_workspace_updated
    ON billing_resolution_cases(workspace_id,updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_billing_resolution_cases_order
    ON billing_resolution_cases(order_id,updated_at DESC);
