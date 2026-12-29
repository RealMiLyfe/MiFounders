# FIN-4 monetization revenue ledger v1

**Status:** Recognition and allocation foundation implemented; ads, marketplace transactions, billing, seller settlement and venture contracting remain disabled/unimplemented.
**Scope:** MiFounders only. FIN-1 remains the authoritative double-entry ledger. This module creates auditable recognition records; it does not move money.

## Supported source types

- `advertising`: advertiser billings and optional publisher/partner share.
- `marketplace_commission`: buyer gross transaction, platform commission, seller/creator payable and tax.
- `venture_management_fee`: approved setup, delivery or management fee associated with a workspace venture.
- `venture_participation_share`: a documented contractual revenue-participation amount owed to MiFounders, supported by a statement and approved agreement reference.

The venture participation type records a contractual revenue share only. It does not issue, represent, value, tokenize or transfer equity, securities or ownership interests. Any equity arrangement requires separate qualified legal review and remains outside this feature.

## Accounting contract

All values are USD integer minor units (cents), never floats. Each event must satisfy:

`gross_amount_minor = platform_revenue_minor + partner_payable_minor + tax_liability_minor`

The service rejects unbalanced inputs, unknown source types, duplicate source references, changed idempotency payloads, cross-workspace venture references, and venture events without an approval/agreement reference.

- Collected event: debit monetization settlement clearing (1020).
- Receivable event: debit accounts receivable (1200).
- Credit the source-specific platform revenue account (advertising 4400, marketplace 4500, venture management 4600, venture participation 4610).
- Credit partner/publisher payable (2300) and tax payable (2400) only when amounts are nonzero.

Journal entries are balanced and immutable through the existing FIN-1 ledger. Corrections require reversal/adjustment entries. The event row is append-only by source and idempotency key and links to its journal entry. Owner/admin authorization is required at the API.

## API

- `POST /api/finance/revenue-events`: owner/admin records a recognized event.
- `GET /api/finance/revenue-events?workspace_id=...`: owner/admin lists recent events.
- `GET /api/finance/dashboard?workspace_id=...`: includes gross recognized monetization, platform revenue, partner payable, tax liability and source breakdown.

Required fields include workspace, source type/reference, idempotency key, gross amount, platform revenue, partner payable, tax liability and settlement state. Venture source types additionally require a same-workspace venture ID and a bounded owner/admin-supplied approval-reference string. The current service stores that reference but does not verify an executed contract or external approval record; contract review remains a manual prerequisite.

## Explicit non-capabilities

This release does not serve ads, track impressions/clicks, contract advertisers, process marketplace purchases, calculate dynamic commissions, onboard sellers, pay publishers, invoice customers, automate venture statements, or execute venture distributions. It must not claim monetization revenue until an authorized operator records a supported source and the linked journal entry posts. No ads or marketplace are enabled by these records.

## Validation

The test suite covers balanced journals, collected versus receivable accounting, source/idempotency uniqueness, tax and partner allocation, venture agreement requirements, workspace isolation, audit-chain integrity, and authenticated API/dashboard reporting. These tests validate accounting code, not the legal enforceability of a venture contract or real settlement.
