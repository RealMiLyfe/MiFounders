-- Store Whop payout gross, fees, and expected net deposit separately.
ALTER TABLE billing_payouts ADD COLUMN fee_minor INTEGER CHECK(fee_minor IS NULL OR fee_minor>=0);
ALTER TABLE billing_payouts ADD COLUMN markup_fee_minor INTEGER CHECK(markup_fee_minor IS NULL OR markup_fee_minor>=0);
ALTER TABLE billing_payouts ADD COLUMN net_amount_minor INTEGER CHECK(net_amount_minor IS NULL OR net_amount_minor>=0);
ALTER TABLE billing_payouts ADD COLUMN fee_paid_by TEXT CHECK(fee_paid_by IS NULL OR fee_paid_by IN ('self','platform'));
ALTER TABLE billing_payouts ADD COLUMN payout_request_id TEXT;
ALTER TABLE billing_payouts ADD COLUMN trace_code TEXT;
ALTER TABLE billing_payouts ADD COLUMN status_detail TEXT;
