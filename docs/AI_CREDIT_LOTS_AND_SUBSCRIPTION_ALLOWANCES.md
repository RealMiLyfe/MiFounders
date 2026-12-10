# FIN-3 credit lots and subscription allowance lifecycle

**Status:** Implemented behind zero-by-default configuration. No subscription allowance amount is selected or enabled by default.
**Denomination:** One credit unit equals one micro-USD. Credits are non-cash service entitlements.

## Credit lots

Migration 0028 adds source-attributed lots for purchased credits, subscription allowances, and operator-issued manual credits. Existing pooled balances are migrated to a non-expiring legacy lot without inventing their original source. Reservations that were already in flight before migration have no lot allocation; if settlement releases unused units, those units are restored into a new legacy lot so the aggregate account and source-lot totals remain reconciled. New reservations allocate lots in deterministic earliest-expiry-first order; non-expiring lots are consumed after expiring lots.

Each reservation stores its lot allocations and allocation sequence. Settlement captures actual usage against the same lots and restores unused amounts to their original source lot. A lot expiring while a request is in flight does not become spendable again when the reservation settles. Unreserved expired balances are removed before balance reads and new reservations.

Purchase refunds can reverse only remaining credits from the original purchase lot. If the credits were spent, reserved, or otherwise unavailable, the refund is flagged for manual reconciliation instead of deducting unrelated credits from the user's other purchases or allowances.

## Subscription-included monthly allowances

Membership activation/update events may issue one allowance lot per membership and billing period. The grant is idempotent on membership ID plus period start. Each lot expires at the authoritative period end. Invalid/missing period timestamps do not grant credits.

Configuration is per product and expressed in micro-USD units:

- `MIFOUNDERS_ALLOWANCE_FOUNDER_MONTHLY_UNITS`
- `MIFOUNDERS_ALLOWANCE_PROFESSIONAL_MONTHLY_UNITS`
- `MIFOUNDERS_ALLOWANCE_BUSINESS_MONTHLY_UNITS`

All defaults are `0`, which disables included allowance issuance. No dollar values or contribution margins have been assumed. The product owner/finance operator must set amounts only after the subscription prices, provider mix, tax treatment, payment costs and contribution-margin buffer are approved.

## API and controls

`GET /api/ai/credits/balance` expires old available lots before returning the balance and now includes source/expiry metadata for active lots. The LiteLLM gateway reserves against available lots before dispatch, captures exact settled usage, releases unused amounts to their original lots, and holds uncertain provider outcomes.

## Open policy gates

- Select and approve plan-specific monthly allowance amounts; configuration remains zero until approved.
- Decide how subscription cancellation, grace periods, upgrades/downgrades and mid-period plan changes affect the already-granted lot (current grant is valid through its original period end).
- Purchased credit lots do not expire by default. Promotional/manual credit expiry and refund-after-spend debt treatment need published terms and legal/accounting review.
- Subscription allowance lots are currently issued from verified membership lifecycle event payloads; sandbox payload contract and period semantics must be validated against the configured Whop account before enabling the feature.
