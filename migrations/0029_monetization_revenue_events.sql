-- Workspace-scoped monetization recognition. These records post into the authoritative FIN-1 ledger.
CREATE TABLE IF NOT EXISTS monetization_revenue_events (
 id TEXT PRIMARY KEY,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 venture_id TEXT REFERENCES businesses(id) ON DELETE SET NULL,
 source_type TEXT NOT NULL CHECK(source_type IN ('advertising','marketplace_commission','venture_management_fee','venture_participation_share')),
 source_id TEXT NOT NULL,
 idempotency_key TEXT NOT NULL,
 currency TEXT NOT NULL CHECK(currency='USD'),
 gross_amount_minor INTEGER NOT NULL CHECK(gross_amount_minor>0),
 platform_revenue_minor INTEGER NOT NULL CHECK(platform_revenue_minor>0),
 partner_payable_minor INTEGER NOT NULL DEFAULT 0 CHECK(partner_payable_minor>=0),
 tax_liability_minor INTEGER NOT NULL DEFAULT 0 CHECK(tax_liability_minor>=0),
 settlement_state TEXT NOT NULL CHECK(settlement_state IN ('collected','receivable')),
 approval_reference TEXT,
 journal_entry_id TEXT NOT NULL UNIQUE REFERENCES finance_journal_entries(id),
 payload_sha256 TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL,
 UNIQUE(workspace_id,idempotency_key),
 UNIQUE(workspace_id,source_type,source_id),
 CHECK(gross_amount_minor=platform_revenue_minor+partner_payable_minor+tax_liability_minor)
);
CREATE INDEX IF NOT EXISTS ix_monetization_revenue_workspace_created
 ON monetization_revenue_events(workspace_id,created_at);
CREATE INDEX IF NOT EXISTS ix_monetization_revenue_venture
 ON monetization_revenue_events(workspace_id,venture_id,created_at);
