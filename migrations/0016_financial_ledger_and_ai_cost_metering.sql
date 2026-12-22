-- FIN-1 double-entry ledger and FIN-2 model cost metering.
-- Shared SQLite/PostgreSQL DDL. All monetary values are integer minor units or micro-USD.
CREATE TABLE IF NOT EXISTS finance_accounts (
 id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 code TEXT NOT NULL, name TEXT NOT NULL,
 account_type TEXT NOT NULL CHECK(account_type IN ('asset','liability','equity','revenue','expense')),
 currency TEXT NOT NULL CHECK(length(currency)=3), is_system INTEGER NOT NULL DEFAULT 0 CHECK(is_system IN (0,1)),
 status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','archived')),
 created_at TEXT NOT NULL, UNIQUE(workspace_id,code,currency), UNIQUE(id,workspace_id,currency)
);
CREATE TABLE IF NOT EXISTS finance_journal_entries (
 id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 source_type TEXT NOT NULL, source_id TEXT NOT NULL, idempotency_key TEXT NOT NULL,
 description TEXT NOT NULL, payload_sha256 TEXT NOT NULL, currency TEXT NOT NULL CHECK(length(currency)=3),
 status TEXT NOT NULL DEFAULT 'posted' CHECK(status IN ('posted','reversed')),
 effective_at TEXT NOT NULL, posted_at TEXT NOT NULL, posted_by TEXT NOT NULL REFERENCES users(id),
 reversal_of TEXT REFERENCES finance_journal_entries(id), UNIQUE(workspace_id,idempotency_key)
);
CREATE INDEX IF NOT EXISTS ix_finance_journal_workspace_date ON finance_journal_entries(workspace_id,effective_at);
CREATE TABLE IF NOT EXISTS finance_journal_lines (
 id TEXT PRIMARY KEY, entry_id TEXT NOT NULL REFERENCES finance_journal_entries(id) ON DELETE RESTRICT,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 account_id TEXT NOT NULL, currency TEXT NOT NULL CHECK(length(currency)=3),
 debit_minor INTEGER NOT NULL DEFAULT 0 CHECK(debit_minor>=0),
 credit_minor INTEGER NOT NULL DEFAULT 0 CHECK(credit_minor>=0),
 memo TEXT NOT NULL DEFAULT '',
 CHECK((debit_minor>0 AND credit_minor=0) OR (credit_minor>0 AND debit_minor=0)),
 FOREIGN KEY(account_id,workspace_id,currency) REFERENCES finance_accounts(id,workspace_id,currency)
);
CREATE INDEX IF NOT EXISTS ix_finance_journal_lines_entry ON finance_journal_lines(entry_id);
CREATE TABLE IF NOT EXISTS finance_audit_events (
 id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 actor_id TEXT REFERENCES users(id), event_type TEXT NOT NULL, details_json TEXT NOT NULL,
 event_seq INTEGER NOT NULL, previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
 created_at TEXT NOT NULL, UNIQUE(workspace_id,event_seq)
);
CREATE INDEX IF NOT EXISTS ix_finance_audit_workspace_seq ON finance_audit_events(workspace_id,event_seq);

CREATE TABLE IF NOT EXISTS model_catalog (
 id TEXT PRIMARY KEY, provider TEXT NOT NULL, model_name TEXT NOT NULL,
 model_tier TEXT NOT NULL CHECK(model_tier IN ('economy','standard','advanced','self_hosted')),
 input_enabled INTEGER NOT NULL DEFAULT 1 CHECK(input_enabled IN (0,1)),
 output_enabled INTEGER NOT NULL DEFAULT 1 CHECK(output_enabled IN (0,1)),
 status TEXT NOT NULL DEFAULT 'disabled' CHECK(status IN ('enabled','disabled','retired')),
 data_policy TEXT NOT NULL DEFAULT 'standard', created_at TEXT NOT NULL,
 UNIQUE(provider,model_name)
);
CREATE TABLE IF NOT EXISTS model_price_versions (
 id TEXT PRIMARY KEY, model_id TEXT NOT NULL REFERENCES model_catalog(id),
 currency TEXT NOT NULL DEFAULT 'USD' CHECK(currency='USD'),
 input_micro_usd_per_million INTEGER NOT NULL CHECK(input_micro_usd_per_million>=0),
 output_micro_usd_per_million INTEGER NOT NULL CHECK(output_micro_usd_per_million>=0),
 cached_input_micro_usd_per_million INTEGER NOT NULL DEFAULT 0 CHECK(cached_input_micro_usd_per_million>=0),
 effective_from TEXT NOT NULL, effective_to TEXT, source_url TEXT NOT NULL DEFAULT '',
 approved_by TEXT REFERENCES users(id), created_at TEXT NOT NULL,
 CHECK(effective_to IS NULL OR effective_to>effective_from)
);
CREATE INDEX IF NOT EXISTS ix_model_prices_effective ON model_price_versions(model_id,effective_from,effective_to);
CREATE TABLE IF NOT EXISTS ai_cost_budgets (
 id TEXT PRIMARY KEY, scope_type TEXT NOT NULL CHECK(scope_type IN ('platform','workspace','user','venture','agent')),
 scope_id TEXT NOT NULL, period_type TEXT NOT NULL CHECK(period_type IN ('daily','monthly')),
 period_start TEXT NOT NULL, currency TEXT NOT NULL DEFAULT 'USD' CHECK(currency='USD'),
 limit_micro_usd INTEGER NOT NULL CHECK(limit_micro_usd>=0),
 reserved_micro_usd INTEGER NOT NULL DEFAULT 0 CHECK(reserved_micro_usd>=0),
 spent_micro_usd INTEGER NOT NULL DEFAULT 0 CHECK(spent_micro_usd>=0),
 status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','paused')),
 updated_at TEXT NOT NULL,
 UNIQUE(scope_type,scope_id,period_type,period_start)
);
CREATE TABLE IF NOT EXISTS ai_model_requests (
 id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE, request_sha256 TEXT NOT NULL,
 workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id TEXT REFERENCES users(id), venture_id TEXT, agent_id TEXT, workflow_id TEXT,
 model_id TEXT NOT NULL REFERENCES model_catalog(id), price_version_id TEXT NOT NULL REFERENCES model_price_versions(id),
 task_class TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('reserved','succeeded','failed','unreconciled','cancelled')),
 input_tokens INTEGER NOT NULL CHECK(input_tokens>=0), output_token_cap INTEGER NOT NULL CHECK(output_token_cap>=0),
 actual_input_tokens INTEGER, actual_output_tokens INTEGER,
 estimated_micro_usd INTEGER NOT NULL CHECK(estimated_micro_usd>=0),
 actual_micro_usd INTEGER CHECK(actual_micro_usd IS NULL OR actual_micro_usd>=0),
 provider_request_id TEXT, error_code TEXT, created_at TEXT NOT NULL, settled_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_ai_requests_workspace_created ON ai_model_requests(workspace_id,created_at);
CREATE INDEX IF NOT EXISTS ix_ai_requests_model_created ON ai_model_requests(model_id,created_at);
CREATE TABLE IF NOT EXISTS ai_cost_reservations (
 id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES ai_model_requests(id) ON DELETE CASCADE,
 budget_id TEXT NOT NULL REFERENCES ai_cost_budgets(id), amount_micro_usd INTEGER NOT NULL CHECK(amount_micro_usd>=0),
 state TEXT NOT NULL CHECK(state IN ('reserved','captured','released')), created_at TEXT NOT NULL, settled_at TEXT,
 UNIQUE(request_id,budget_id)
);
CREATE TABLE IF NOT EXISTS ai_usage_settlements (
 id TEXT PRIMARY KEY, request_id TEXT NOT NULL UNIQUE REFERENCES ai_model_requests(id) ON DELETE CASCADE,
 provider_receipt_id TEXT, input_tokens INTEGER NOT NULL CHECK(input_tokens>=0),
 output_tokens INTEGER NOT NULL CHECK(output_tokens>=0), actual_micro_usd INTEGER NOT NULL CHECK(actual_micro_usd>=0),
 price_version_id TEXT NOT NULL REFERENCES model_price_versions(id), reconciled INTEGER NOT NULL DEFAULT 0 CHECK(reconciled IN (0,1)),
 created_at TEXT NOT NULL
);

-- Whop is the selected payment processor. Only verified webhook events are inserted here.
-- Raw event payloads are minimized/redacted by the webhook adapter before persistence.
CREATE TABLE IF NOT EXISTS billing_provider_events (
 id TEXT PRIMARY KEY, provider TEXT NOT NULL CHECK(provider IN ('whop')),
 provider_event_id TEXT NOT NULL, event_type TEXT NOT NULL, payload_json TEXT NOT NULL,
 processing_status TEXT NOT NULL DEFAULT 'received' CHECK(processing_status IN ('received','processed','failed','ignored')),
 received_at TEXT NOT NULL, processed_at TEXT, error_code TEXT,
 UNIQUE(provider,provider_event_id)
);
CREATE INDEX IF NOT EXISTS ix_billing_provider_events_status ON billing_provider_events(provider,processing_status,received_at);
