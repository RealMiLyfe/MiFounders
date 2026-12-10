# MiFounders — Whop sandbox billing implementation

**Scope:** MiFounders only. This adapter is sandbox-first and never enables production checkout automatically.

## Implemented

- Server-created checkout configurations using Whop's current `POST /api/v1/checkout_configurations` contract, an existing `plan_` variant, a `biz_` account ID, `metadata` containing MiFounders order/user IDs, a pinned `Api-Version-Date`, and a stable `Idempotency-Key`.
- Local billing order persisted before the provider request; the returned checkout ID and purchase URL are stored so a repeated idempotency key recovers the same checkout.
- Checkout product IDs are environment configuration, not client-supplied prices. The browser can only choose a known product key.
- Sandbox-only checkout gate. `WHOP_ENVIRONMENT=production` is rejected by the API even if production credentials are present.
- Raw-body webhook verification via Whop's official Python SDK `whop_sdk.lib.verify_webhook.unwrap` (Standard Webhooks); the SDK validates the timestamp/signature.
- Webhook delivery inbox keyed by the frozen `webhook-id` header; repeated deliveries do not duplicate posting.
- Confirmed payment receipts create a double-entry debit to Whop processor clearing and credit to the appropriate deferred liability/revenue account.
- AI-credit purchases create a corresponding credit-liability journal entry and append-only credit grant event. One credit unit equals one micro-USD. The FIN-3 meter reserves the estimated maximum cost before a LiteLLM request, captures exact settled provider cost, releases the unused reserve, and holds credits when provider outcomes are uncertain. Subscription-included allowance issuance and credit lot/expiry handling are not yet implemented.
- Membership activation/update/deactivation synchronizes local subscription and entitlement records.
- Only a Whop refund with `status=succeeded` is posted. Pending/failed/canceled refunds do not affect the ledger. A first full refund reverses the original journal; partial refunds post an incremental debit to the order's deferred liability and credit to Whop clearing. Multiple partial refunds are accumulated, capped at the original paid amount, and a final refund after earlier partials posts only its own increment. Full cumulative subscription refunds deactivate the entitlement. Unsupported currencies/precision, over-refunds, and missing source postings remain reconciliation exceptions.
- Payout events are recorded in an account-level register with gross amount, payout fee, markup fee, Whop `fee_type` (`inclusive` or `exclusive`), expected net amount, request ID, trace code, and status detail when supplied. Bank reconciliation compares the bank deposit to net amount and permits matching only completed payouts. Missing/unsupported net amounts remain manual exceptions.
- Dispute events mark the order disputed and suspend the associated entitlement.
- Authenticated order status and entitlement endpoints, plus an operator-only billing reconciliation exception endpoint.
- Financial command UI and `GET /api/finance/dashboard`: gross/net cash receipts, confirmed refunds, exact metered AI cost, allocated payout/markup fees, contribution estimate, budgets, costs by agent and venture, subscriptions, credit balances, and billing order statuses.

## Whop sandbox configuration

Put these values in the staging host's secret manager (or an untracked local env file). Never paste the API key or webhook secret into chat, GitHub issues, source files, or a public support ticket.

```dotenv
WHOP_ENVIRONMENT=sandbox
WHOP_API_KEY=<sandbox account API key>
WHOP_WEBHOOK_SECRET=<sandbox ws_ signing secret>
WHOP_ACCOUNT_ID=biz_...
WHOP_API_VERSION_DATE=2026-12-09-1
WHOP_VARIANT_FOUNDER_MONTHLY=plan_...
WHOP_VARIANT_PROFESSIONAL_MONTHLY=plan_...
WHOP_VARIANT_BUSINESS_MONTHLY=plan_...
WHOP_VARIANT_AI_CREDITS_SMALL=plan_...
WHOP_VARIANT_AI_CREDITS_MEDIUM=plan_...
WHOP_VARIANT_AI_CREDITS_LARGE=plan_...
WHOP_VARIANT_SERVICE=plan_...
WHOP_CREDITS_SMALL_UNITS=0
WHOP_CREDITS_MEDIUM_UNITS=0
WHOP_CREDITS_LARGE_UNITS=0
```

All three required credentials (`WHOP_API_KEY`, `WHOP_WEBHOOK_SECRET`, `WHOP_ACCOUNT_ID`) must be present together. Staging preflight rejects partial configuration and any non-sandbox Whop environment. A checkout also requires an HTTPS `MIFOUNDERS_PUBLIC_BASE_URL`. For operator payout allocations, configure `MIFOUNDERS_FINANCE_ADMIN_KEY` (32+ random characters) and `MIFOUNDERS_FINANCE_ADMIN_USER_ID` (the existing MiFounders user ID of the accountable finance operator); the shared admin key alone is not accepted as a ledger actor.

Create the product variants in the Whop sandbox business first. Configure the exact `plan_` variant IDs. The application does not invent prices or amounts; Whop's configured variant controls the buyer price. Credit unit counts are integer micro-USD units (1 unit = $0.000001); a bundle configured for 5,000,000 units represents $5.00 of provider-cost-denominated usage capacity. Keep bundle counts at zero until retail price, contribution margin, taxes, and included-allowance policy are approved.

Use a separate sandbox Account API key. The full-access key is not needed for this integration. Grant only the checkout configuration creation permission required by the endpoint; create the webhook in the sandbox dashboard and store its `ws_` secret. Do not reuse sandbox credentials in production.

## Webhook setup

Create a webhook in the sandbox dashboard with API version `v1`, pin the date to the version used by the app, and point it to:

`https://<staging-host>/api/webhooks/whop`

Subscribe to:
- `payment.succeeded`
- `payment.failed`
- `payment.requires_action`
- `membership.activated`
- `membership.updated`
- `refund.created`
- `refund.updated`
- `dispute.created`
- `dispute.updated`
- `payout.created`
- `payout.updated`
- `payout.reversed`

Whop requires a publicly reachable HTTPS endpoint. It retries failed deliveries and may deliver the same event more than once. The route verifies the exact raw body and returns promptly; event processing is limited to local DB operations.

## Reconciliation and accounting boundaries

- Customer payment amount is read from Whop's exact decimal-string amount and decimal precision; non-USD or unsupported precision is held for manual reconciliation rather than converted with floating point.
- Gross payment is posted to a Whop processor-clearing asset account. Subscription, AI-credit and service receipts are credited to separate deferred liability accounts. Revenue recognition is intentionally not inferred from a payment.
- A first full successful refund reverses the original journal entry. Partial successful refunds post idempotent incremental liability/processor-clearing adjustments; the cumulative refunded amount cannot exceed the original payment. A full refund after earlier partial refunds posts only the remaining amount rather than reversing the original payment twice. For AI-credit purchases, each partial refund reverses the cumulative proportional credit units using integer half-up allocation. If the available balance is insufficient, the provider refund and ledger adjustment are recorded while the order is flagged for finance reconciliation; the balance is never made negative.
- Disputes are not treated as refunds. They suspend entitlement and remain an open financial exception until a final resolution is received and mapped.
- Whop withdrawals are captured in an account-level register. The withdrawal API exposes `fee_type` (`inclusive`/`exclusive`), `fee_amount`, and `markup_fee`; related payout representations may also expose `fee_paid_by` and `net_amount`. MiFounders stores these fields when present, derives net only when the fee semantics are deterministic, and rejects contradictory fields for automatic bank matching. Inclusive/self-paid fees reduce the deposit; exclusive fees are added on top so the recipient receives the requested amount; platform-paid fees do not reduce the workspace deposit. The operator must match the completed withdrawal's net deposit to bank evidence before allocation. The operator then supplies the exact source payment orders and each order's gross/fee/markup share. The API validates that allocations equal the withdrawal gross and fee totals, the matched bank net, unrefunded/unallocated source-payment balances, and available workspace processor-clearing balances. It posts immutable, idempotent double-entry transfers per workspace: bank cash debit, processor-clearing credit, and workspace-borne payout/markup fee expenses where applicable. Platform-paid fees are not charged to workspaces. A repeated identical allocation returns the original journal entries; a conflicting allocation is rejected. Reversed withdrawals, non-USD payouts, unmatched deposits, unknown fee treatment, and incomplete source mappings remain manual exceptions. This is not an automated allocation of Whop's internal ledger statement: the finance operator must provide and verify the source-order mapping. See [Whop payout/withdrawal fields](https://docs.whop.com/api-reference/withdrawals/retrieve-withdrawal) and [Whop global payouts guide](https://whop.com/blog/global-payouts-api/).
- AI credit grants use micro-USD units and are spendable only through the metered gateway's reserve/capture/release path. Subscription-included allowance issuance, lot-level expiration, promotional-credit ordering, and refund-after-spend edge cases still require implementation and legal/accounting approval.
- Provider usage remains exact in the FIN-2 micro-USD subsidiary meter. Settled provider cost posts to the double-entry GL by aggregating exact workspace usage and rounding the cumulative total half-up to cents; each new settlement posts only the incremental difference. This prevents many sub-cent requests from disappearing from the GL while avoiding a one-cent minimum per request. The workspace row is locked during the PostgreSQL accrual calculation.
- Dashboard contribution is explicitly a management estimate, not GAAP profit. It excludes processor fees, taxes, hosting, support, other operating costs, and deferred revenue recognition.

## AI credit usage

The authenticated user balance endpoint is `GET /api/ai/credits/balance?workspace_id=...`. The response reports the available micro-USD balance and recent reservations. The LiteLLM gateway rejects dispatch if the user's prepaid balance cannot cover the conservative request reservation. On a successful provider response, the exact FIN-2 settled micro-USD cost is captured and the unused amount is released. A timeout, missing usage, unpriced cache-write, or uncertain provider outcome holds the reserved credits for finance reconciliation; the system does not silently refund a potentially billable call. No subscription-included monthly allowance is granted yet, and credit balances are not cash, transferable stored value, or peer-to-peer funds.

## Operator payout allocation API

After a completed payout is matched through `POST /api/admin/billing/payouts/{payout_id}/reconcile`, the finance operator can allocate it through `POST /api/admin/billing/payouts/{payout_id}/allocate` using the finance-admin header:

```json
{
  "allocations": [
    {
      "order_id": "<confirmed MiFounders billing order ID>",
      "gross_amount_minor": 10000,
      "fee_minor": 250,
      "markup_fee_minor": 50
    }
  ]
}
```

The amounts above are illustrative integer USD cents. The sum of gross allocations must equal the payout gross. For workspace-borne fees, fee and markup shares must sum to the provider totals. For platform-paid fees, workspace fee allocations must be zero. The sum of calculated net deposits must equal the already matched bank amount. Each order must be a confirmed USD payment with sufficient unrefunded and previously unallocated processor-clearing balance. A payout may span multiple workspaces; submit one allocation per source order. Successful allocation writes immutable journal entries and cannot be edited. An identical retry is idempotent; a changed retry is rejected. Reconcile and verify the underlying Whop payout, bank statement, and source payment report before submitting. Do not use this endpoint to distribute venture proceeds or user balances.

## Sandbox acceptance checklist

1. Add sandbox secrets and variant IDs to the deployment secret manager.
2. Deploy a dedicated MiFounders staging host with PostgreSQL and HTTPS.
3. Create the sandbox webhook with the event list above and save the signing secret.
4. Confirm `GET /api/billing/status` reports sandbox credentials configured.
5. Register a sandbox checkout for an authorized workspace and confirm the returned URL host is `sandbox.whop.com`.
6. Complete a Whop test-card checkout.
7. Verify the order changes to `paid` only after a verified `payment.succeeded` event and exactly one balanced ledger entry exists.
8. Replay the same webhook and verify no second journal entry or credit grant appears.
9. Activate/deactivate a test membership and verify entitlement state changes.
10. Exercise a pending then succeeded full refund and verify one reversal entry; test multiple partial refunds, a partial-then-final refund, proportional AI-credit reversals, webhook replay, and over-refund rejection; verify dispute handling.
11. Verify all webhook deliveries return 2xx and the Whop delivery dashboard shows successful delivery.

## Still gated

- No Whop sandbox API key, signing secret, account ID, plan IDs, or public staging URL are currently configured in the repository.
- No live sandbox checkout or webhook delivery has been performed from this code branch.
- No live bank statement or real Whop withdrawal has been reconciled. The operator-driven allocation and workspace ledger posting code is implemented but has only automated synthetic test coverage.
- Production API key, production webhook, production checkout, real charges, payout movement, credit consumption, and accountant/legal approval remain disabled/outstanding.

Official references:
- https://docs.whop.com/developer/quickstart
- https://docs.whop.com/developer/guides/webhooks
- https://docs.whop.com/api-reference/checkout-configurations/create-a-checkout-configuration
- https://docs.whop.com/api-reference/refunds/refund
