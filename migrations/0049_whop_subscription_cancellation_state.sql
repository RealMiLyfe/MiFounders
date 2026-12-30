-- Preserve scheduled membership cancellation state without changing active entitlement.
CREATE TABLE IF NOT EXISTS billing_subscription_cancellation_state (
    membership_id TEXT PRIMARY KEY REFERENCES billing_subscriptions(membership_id) ON DELETE CASCADE,
    cancel_at_period_end INTEGER NOT NULL DEFAULT 0 CHECK(cancel_at_period_end IN (0,1)),
    cancels_at TEXT,
    updated_at TEXT NOT NULL
);
