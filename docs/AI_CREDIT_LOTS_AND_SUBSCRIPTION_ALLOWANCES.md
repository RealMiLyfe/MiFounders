# FIN-3 Credit Lots and Subscription Allowance Operations

**Status:** Implemented in the application; commercial allowance values remain disabled by default. This guide describes the current canonical implementation, not authorization to activate AI providers, issue paid credits, or open billing.

**Denomination:** One credit unit equals one micro-USD of provider cost. Credits are application service-use entitlements, not cash, deposits, transferable stored value, or a promise of a particular model.

## Canonical implementation

- Migration: `0030_ai_credit_lots_and_expiry.sql`.
- Service: `app/ai_credit_meter.py`.
- Authenticated balance endpoint: `GET /api/ai/credits/balance`.
- Whop lifecycle and refund processing: `app/main.py`.
- Primary regression coverage: `tests/test_planning_gateway.py` and the Whop credit/refund cases in `tests/test_app.py`.

The old PR #7 migration number and schema are superseded. Do not reintroduce migration `0028_ai_credit_lots_and_allowances.sql`; migrations are forward-only and the canonical migration 0030 has additional order linkage, idempotency, reservation allocation and event fields.

## Lot and reservation model

`ai_credit_accounts.balance_units` remains the aggregate compatibility balance. `ai_credit_lots` records source, original grant, remaining available units, optional billing order/period, idempotency key, expiry and lifecycle status. Existing pooled balances are migrated into non-expiring legacy lots without inventing their original source.

Supported lot sources are `purchase`, `subscription_allowance`, `manual`, and `legacy`. Grant idempotency is keyed by a stable idempotency key; replay with changed terms is rejected. New expiry values must be offset-aware ISO-8601 timestamps and are normalized to UTC before storage. Expiry comparisons use timezone-aware instants, not lexicographic string ordering.

A reservation allocates expiring lots first, earliest expiry first, then non-expiring lots. The allocation records preserve the source lots and the amounts reserved, consumed and released. Settlement captures actual provider usage against the reserved allocations and returns unused units only to the original lot when that lot is still active and unexpired. If a lot expires or is revoked while work is in flight, unused reserved units are not made spendable again.

Unreserved expired units are removed before balance reads and new reservations. PostgreSQL credit mutations use a consistent account-before-lot row-lock order to avoid deadlocks between balance/expiry operations and reservations or settlements. A reservation or settlement with uncertain provider outcome remains held for reconciliation; it is not silently refunded.

## Purchase credits and refunds

Successful Whop purchase events grant a source-attributed purchase lot. The default purchase-credit expiry is zero (no expiry). An optional policy can be configured with `MIFOUNDERS_AI_PURCHASE_CREDIT_EXPIRY_DAYS`, bounded from 0 through 3650 days. Do not set a nonzero value without approved published terms and legal/accounting review.

Refund reversals target only the original purchase's lots. They never deduct unrelated subscription or manual lots. If the source purchase has insufficient unreserved available credits because units were spent, reserved, expired or otherwise unavailable, the remaining source lot is frozen/revoked and the order is marked for manual reconciliation. This avoids silently creating a negative balance or clawing back unrelated credits.

Partial AI-credit refunds use cumulative proportional unit reversal with integer rounding and idempotent refund event tracking. The refund/payment ledger entries remain separate from credit-lot adjustments. Reconciliation is required whenever the source-lot reversal cannot be completed exactly.

## Subscription-included allowances

Membership activation/update events can issue one allowance lot per membership and billing period. The idempotency key is based on membership ID plus period start. The grant expires at the authoritative provider period end. Missing or invalid period timestamps do not issue a grant.

The current product mapping and environment variables are:

| Whop product key | Environment variable |
| --- | --- |
| `founder_monthly` | `MIFOUNDERS_AI_ALLOWANCE_FOUNDER_MONTHLY_MICRO_USD` |
| `professional_monthly` | `MIFOUNDERS_AI_ALLOWANCE_PROFESSIONAL_MONTHLY_MICRO_USD` |
| `business_monthly` | `MIFOUNDERS_AI_ALLOWANCE_BUSINESS_MONTHLY_MICRO_USD` |

All three values default to `0`, which disables included allowance issuance. No plan amount, cost margin, or provider mix is assumed. Finance/product owners must approve amounts only after subscription pricing, expected model mix, tax/payment costs, refund exposure and a contribution-margin buffer are documented.

A full subscription refund revokes remaining allowance units for the relevant membership/order. Previously used or reserved units cause a reconciliation-required outcome; they are not silently clawed back. Partial subscription refunds do not guess a proration: they remain reconciliation-required until a documented policy exists. Membership cancellation, grace-period and plan-change semantics require explicit product policy; current grants retain their original period-end expiry.

## Balance and reconciliation controls

The authenticated balance endpoint expires eligible lots before returning the user's available balance, recent reservations and bounded lot metadata. It is workspace/user scoped.

Operational reconciliation should verify:

1. The aggregate account balance equals the sum of available lot balances for that account.
2. Each reserved allocation is represented once and belongs to the same workspace/user as its reservation and source lot.
3. Captured plus released amounts reconcile to the reservation amount; expired/revoked releases are not returned to available balance.
4. Lot events and billing refund events are idempotent and source-attributed.
5. Any refund shortfall, used/reserved subscription allowance, invalid timestamp or account/lot mismatch is visible for manual reconciliation.

Do not manually edit balances or lot rows to resolve an exception. Preserve evidence and use an audited, idempotent adjustment/reversal path.

## Open policy and release gates

- Choose subscription allowance amounts; all remain zero until explicitly approved.
- Validate current Whop sandbox event payloads and authoritative period fields for each configured product before enabling allowance issuance.
- Define cancellation, grace period, upgrade/downgrade, renewal and mid-period plan-change treatment.
- Define partial subscription-refund proration and spent/reserved allowance recovery.
- Decide whether promotional/manual credits expire and publish terms before configuring expiry.
- Decide refund-after-spend customer debt and service suspension treatment; do not invent negative balances.
- Complete Whop sandbox acceptance, ledger reconciliation and accounting/legal review.
- Keep `MIFOUNDERS_AI_ENABLED=false` and all model catalog entries disabled until provider privacy, usage attribution, budgets and separate release approvals are satisfied. Arena AI remains disabled.

This guide is implementation documentation, not evidence that Whop sandbox acceptance, live payment processing, provider dispatch, legal approval or production readiness has been completed.
