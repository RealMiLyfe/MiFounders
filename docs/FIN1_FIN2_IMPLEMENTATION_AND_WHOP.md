# FIN-1 / FIN-2 Implementation Notes and Whop Payment Integration

**Version:** 1.1.0  
**Date:** 2026-12-10  
**Repository:** RealMiLyfe/MiFounders  
**Branch:** mifounders/ai-workforce-runtime-v1

## Decisions

- FIN-1: double-entry accounting foundation, immutable posted journal lines, reversals rather than edits, and a per-workspace hash-chained financial audit trail.
- FIN-2: versioned model catalog/prices, integer micro-USD estimates, workspace and platform budget reservations, cached-input-aware usage settlements, and cost attribution.
- Payments: **Whop is the selected payment and subscription processor**. It is not yet connected to a live account. Use Whop sandbox first; never accept browser redirects as proof of payment.

## What has been added

### Database migrations 0016–0027

- Workspace-scoped chart of accounts, journal entries, journal lines, and finance audit chain.
- Model catalog and effective-dated model price versions.
- Workspace/platform AI budgets with reserved and spent micro-USD.
- AI model request records with user, workspace, venture, agent, workflow, model, price version, token caps, estimated and actual costs.
- Multi-scope reservation rows and provider usage settlement records.
- Idempotent Whop webhook inbox (billing_provider_events) for verified events only.
- Migration 0017 adds an atomic dispatch_started_at marker to prevent a crash/retry from dispatching the same reserved request twice.
- Migration 0018 seeds nine provider aliases (three tiers each for OpenAI, Anthropic, and Google) with dated reference prices. Every model starts disabled.
- Migration 0019 records cached_input_tokens in usage settlements so cache reads can be priced separately.
- Migration 0020 adds model-specific max_input_tokens limits to prevent requests from crossing into higher-priced context tiers without a matching price version.
- Migration 0021 adds Whop billing orders, subscriptions, entitlements, AI credit balances/events, refunds, and account-level payout reconciliation records.
- Migration 0022 corrects GPT-6 Luna input/output/cache reference rates.
- Migration 0023 adds Whop payout gross/fee/markup/net amounts, payout request ID, trace code, and status detail; migration 0024 adds the documented Whop withdrawal `fee_type`.
- Migration 0025 adds immutable source-order payout allocations and workspace ledger allocation metadata.
- Migration 0026 adds request-level prepaid AI credit reservations and append-only reserve/capture/release/held events.
- Migration 0027 adds concrete provider API model IDs behind the nine stable LiteLLM aliases, conservative input caps, current versioned standard/cached-input prices, and a scheduled Gemini 3.8 Flash price change for 2027-01-01.

All financial amounts in the cost meter use integer micro-USD. General-ledger journal amounts use integer currency minor units. Do not mix these denominations; aggregate sub-cent AI expenses before posting to a conventional cent-denominated GL.

### FIN-1 service and authenticated API

- app/finance_ledger.py: create accounts, post balanced journal entries, reject changed-payload idempotency-key reuse, reverse entries with a new opposite entry, and verify the audit hash chain.
- POST /api/finance/accounts: workspace owner/admin only.
- POST /api/finance/journal-entries: workspace owner/admin only.
- POST /api/finance/journal-entries/{entry_id}/reverse: workspace owner/admin only.
- GET /api/finance/journal-entries: workspace owner/admin only.
- GET /api/finance/audit/verify: workspace owner/admin only.

Posted journal lines are not edited or deleted through the service. Corrections use a separately posted reversal. Hash chaining is tamper-evident, not an independently immutable archive against a database administrator who can rewrite the database.

### FIN-2 cost meter and controls

- app/ai_cost_meter.py: deterministic integer micro-USD cost estimation, price-version validation, reservation, settlement, and confirmed-failure release.
- A request must reserve both a matching workspace budget and the global platform budget before dispatch.
- Reservations are recorded against both budgets atomically within the caller's database transaction.
- Provider usage cannot exceed the reserved input/output token caps or reserved amount; out-of-cap usage is rejected for manual reconciliation rather than silently increasing spend.
- Budget updates use conditional SQL updates to protect against concurrent overspend.
- Workspace owner/admin APIs: POST /api/ai/budgets, GET /api/ai/budgets, GET /api/ai/usage. Members see only their own request records.
- Operator-only APIs, disabled unless MIFOUNDERS_FINANCE_ADMIN_KEY is configured with a high-entropy secret: POST /api/admin/ai/models (new models start disabled); POST /api/admin/ai/models/{model_id}/prices; POST /api/admin/ai/models/{model_id}/enable (requires a current price version); POST /api/admin/ai/platform-budgets.

The planning gateway is now wired through a LiteLLM Proxy adapter. It reserves active current-period workspace and platform budgets through reserve_request before dispatch, requires provider-reported prompt/completion usage and cached-token details when available, and settles through settle_request using the stored MiFounders price version and cached-input rate. If the provider omits cached-token details, all input is conservatively charged at the normal input rate. Uncertain outcomes are marked unreconciled and keep the reservation held. The planning endpoint supplies workspace/user attribution and accepts an Idempotency-Key. See docs/LITELLM_METERED_GATEWAY.md. FIN-3 also reserves the same estimated micro-USD amount from the user's prepaid balance before dispatch, captures exact settled cost, releases unused credits, and holds credits for uncertain outcomes. One credit unit equals one micro-USD. See docs/LITELLM_METERED_GATEWAY.md.

### FIN-3 prepaid AI credit controls

- One credit unit equals one micro-USD; balances are service-use entitlements, not cash or transferable stored value.
- app/ai_credit_meter.py reserves the conservative estimated cost before dispatch, captures the exact settled cost, releases the unused reservation, and records an append-only event for each transition.
- If provider outcome or usage is uncertain, the credit reservation is held for reconciliation and cannot be silently refunded.
- GET /api/ai/credits/balance exposes the authenticated user's available balance and request reservations.
- Insufficient prepaid credits block model dispatch. Subscription-included allowance issuance, credit lots/expiry and refund-after-spend policy remain open; keep bundle amounts zero until price/margin/tax policy is approved.

### Whop payout allocation

- Bank matching remains an explicit finance-operator evidence step.
- After a completed USD payout is matched, POST /api/admin/billing/payouts/{payout_id}/allocate accepts source order IDs and exact gross/fee/markup shares.
- The API validates unrefunded/unallocated source payments, payout gross/fees, matched bank net and workspace processor-clearing balances before posting balanced bank-cash, clearing and fee-expense entries.
- Allocation records are immutable and idempotent; conflicting reallocation is rejected. The finance admin must have both MIFOUNDERS_FINANCE_ADMIN_KEY and MIFOUNDERS_FINANCE_ADMIN_USER_ID configured so journal entries have an accountable user actor.
- This is an operator-provided mapping, not an automatic import of Whop's internal ledger statement. Payout reversal accounting and automated bank-statement ingestion remain open.

## Whop integration contract

Whop is the sole selected payment processor for MiFounders subscriptions, checkout, one-time credit purchases, and service checkout unless a later version explicitly changes this decision.

Expected flow:
1. Create checkout server-side using a configured Whop product/plan or checkout configuration.
2. Include a MiFounders-generated order/reference ID and authenticated application user ID in checkout metadata. Do not place secrets or private business data in metadata.
3. Send the customer to Whop checkout. Do not grant entitlements from a client redirect or success page.
4. Receive Whop's signed server-to-server webhook over HTTPS.
5. Verify the webhook signature using Whop's current official verification method and configured webhook secret before persisting or processing it. Reject invalid signatures and replayed event IDs.
6. Persist the verified event ID in billing_provider_events with unique provider/event ID. Process each event idempotently.
7. Retrieve/validate authoritative payment or membership state with Whop when needed. A successful payment event is not the same as cash settlement; maintain a Whop clearing/receivable account until payout/settlement reconciliation.
8. Map payment, refund, dispute, and membership lifecycle events to local order, subscription, entitlement, and double-entry postings. Use reversals/adjustments for refunds and disputes; never delete the original posting.
9. Reconcile Whop payment reports and payouts against invoices, processor fees, refunds, disputes, and bank deposits.

Important guardrails:
- The webhook route must use the exact current Whop signature verification contract; do not invent header names or implement an assumed HMAC scheme.
- Use sandbox credentials and sandbox events first. Live API key and webhook secret belong only in the deployment secret manager.
- The Whop company/account ID and product/plan IDs are configuration, not source-code constants.
- Grant subscription entitlements only after verified server-side payment/membership state.
- Confirm event names and payload fields against the account's configured webhook catalog before mapping.
- Never store card data in MiFounders.
- Do not use Whop transfers/payout APIs for user balances, equity, or venture distributions without separate legal/finance authorization.

Whop developer references:
- Checkout API guide: https://whop.com/blog/integrate-checkout-api/
- REST API overview and payment lifecycle: https://whop.com/blog/how-to-use-the-whop-api/
- Subscription app and membership lifecycle: https://whop.com/blog/build-subscription-app/
- Official API docs: https://docs.whop.com/

## Current status — do not overstate

Implemented in the feature branch:
- Migrations 0016–0017 schema.
- Double-entry ledger service and audit chain.
- Journal post/idempotency/reversal functions.
- Cost estimation and hierarchical reservation/settlement service.
- Authenticated workspace ledger and budget/usage routes.
- Operator-controlled model catalog, price version, and platform budget routes.
- Whop verified-event inbox table.

Implemented after the original FIN-1/FIN-2 foundation:
- LiteLLM planning dispatch now reserves budgets before the provider call, settles normalized token usage after the call, and posts provider expense to the double-entry ledger in USD cents while retaining exact micro-USD in the usage meter.
- Whop sandbox checkout creation, official SDK signature verification, webhook deduplication, payment receipt postings, membership entitlement sync, idempotent full and partial refund ledger postings, proportional AI-credit refund reversals, dispute suspension, and reconciliation exception APIs. Whop withdrawal events now capture inclusive/exclusive `fee_type` plus compatible `fee_paid_by`/`net_amount` fields when supplied; operator-driven payout allocations validate source orders and post idempotent balanced bank-cash, processor-clearing, and payout-fee journal entries per workspace. Allocated payout fees are included in workspace and venture financial reporting.
- Financial Command dashboard/API with revenue receipts, refunds, AI costs, budgets, agent/venture cost attribution, subscriptions, and credit balances. Migration 0026 and FIN-3 now reserve the estimated micro-USD credit amount before LiteLLM dispatch, capture exact settled usage, release the unused balance, and hold credits when provider outcomes are uncertain; an authenticated per-user credit balance endpoint is available.

Still not implemented or validated:
- Live provider test against a deployed private LiteLLM Proxy and provider accounts.
- Live Whop sandbox checkout/webhook drill, real bank-evidence reconciliation, and subscription-included AI allowance issuance, credit expiry/lot accounting, live provider settlement, and credit reconciliation. Payout allocation has automated synthetic coverage but awaits a real Whop withdrawal and operator-verified source-order mapping.
- Production Whop checkout, formal accountant/legal review, and independent audit archive.
- Chart-of-accounts seed/close process, formal accountant review, legal/tax review, and independent audit archive.
- Automated CI result for migration 0025 and the new payout allocation suite at the final implementation head.

No provider or Whop credentials were requested or committed. No live model call, sandbox checkout, production payment, or money movement was performed. Keep all models disabled and production billing locked until staging credentials, live sandbox drills, account-specific pricing, and formal acceptance gates pass.

## Whop API version pin

The sandbox adapter now defaults to Whop's current documented API version date, `2026-12-23`, while retaining the `WHOP_API_VERSION_DATE` environment override. The adapter remains sandbox-only for checkout; `WHOP_ENVIRONMENT=production` is rejected before any network call. This is a mocked contract update only, not a real sandbox acceptance or payment test.

## Resolution-center case decisions and refund ordering

The current Whop webhook contract includes `resolution_center_case.decided` with `outcome` (`customer_won`, `merchant_won`, `withdrawn`) and an independent `refund` value (`none`, `merchant`, `platform`). Wave 41 adds migration `0049_whop_resolution_cases.sql` to persist case state without storing buyer PII, restores a suspended subscription entitlement only when the merchant wins or the case is withdrawn and the refund is `none` or `platform`, and keeps customer-won/merchant-refund cases disputed until the refund event posts the ledger reversal. Refund processing now accepts an order in `disputed` status so a refund arriving after a case-open event is not incorrectly forced into reconciliation.

Mocked regression tests cover merchant-win restoration and customer-win refund-after-dispute ordering. This is not a live Whop sandbox acceptance; webhook subscription configuration, real delivery ordering, provider secret rotation and settlement reconciliation remain open.

## Scheduled subscription cancellation and canceled payment events

Wave 42 adds migration `0050_whop_subscription_cancellation_state.sql` and handles Whop's `membership.cancel_at_period_end_changed` event. The scheduled-cancellation flag and `cancels_at` date are exposed with workspace-scoped entitlement reads; a scheduled cancellation does **not** revoke access early. Entitlements remain active until the membership is actually deactivated or otherwise becomes ineligible. The flag is cleared on deactivation/cancellation.

The `payment.canceled` event now marks only unpaid checkout orders as failed with a stable `payment_canceled` reason; it does not create revenue or a ledger entry. Mocked tests cover schedule-on/schedule-off/deactivation and canceled checkout behavior. No Whop network call or live payment is made.
