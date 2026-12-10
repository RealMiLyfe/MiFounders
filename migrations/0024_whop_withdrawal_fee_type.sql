-- Store the documented Whop withdrawal fee treatment.
-- fee_type='inclusive': fees reduce the recipient's deposit.
-- fee_type='exclusive': fees are added on top of the requested withdrawal amount.
ALTER TABLE billing_payouts ADD COLUMN fee_type TEXT CHECK(fee_type IS NULL OR fee_type IN ('inclusive','exclusive'));
