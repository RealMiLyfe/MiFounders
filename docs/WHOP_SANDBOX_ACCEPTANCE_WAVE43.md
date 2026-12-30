# Whop sandbox acceptance checklist — Wave 43

**Current state:** sandbox adapter and mocked webhook lifecycle tests exist; no real sandbox checkout or webhook acceptance has been performed. Production checkout remains blocked.

## Configuration preflight

Set these values only in the staging secret manager/environment, never in Git or chat:

- WHOP_ENVIRONMENT=sandbox
- WHOP_API_KEY
- WHOP_WEBHOOK_SECRET
- WHOP_ACCOUNT_ID
- MIFOUNDERS_PUBLIC_BASE_URL — public HTTPS staging URL
- WHOP_API_VERSION_DATE=2026-12-23
- In the Whop sandbox dashboard, pin the sandbox API key's stored `api_version_date` to `2026-12-23` as well. The adapter sends an explicit `Api-Version-Date` header for outbound calls, but the API-key pin is separate and controls versioned webhook payloads. Verify both before webhook acceptance; see [Whop API versioning](https://docs.whop.com/developer/api/versioning).
- WHOP_VARIANT_FOUNDER_MONTHLY
- WHOP_VARIANT_PROFESSIONAL_MONTHLY
- WHOP_VARIANT_BUSINESS_MONTHLY
- WHOP_VARIANT_AI_CREDITS_SMALL, WHOP_VARIANT_AI_CREDITS_MEDIUM, WHOP_VARIANT_AI_CREDITS_LARGE
- WHOP_VARIANT_SERVICE
- Positive integer WHOP_CREDITS_SMALL_UNITS, WHOP_CREDITS_MEDIUM_UNITS, WHOP_CREDITS_LARGE_UNITS

Run: python scripts/whop_sandbox_preflight.py

The preflight makes no network requests and never prints secret values. READY means configuration is present; it does not prove credentials, variants, checkout, webhooks or ledger settlement work.

## Webhook events currently processed

Subscribe the sandbox endpoint only to events currently consumed by the MiFounders billing handler:

| Event | MiFounders behavior |
|---|---|
| payment.succeeded | Mark order paid; post ledger; grant credit lots when applicable. |
| payment.failed | Mark unpaid checkout failed. |
| payment.requires_action | Mark order as requiring buyer action. |
| payment.canceled | Mark unpaid checkout failed with payment_canceled; no ledger post. |
| membership.activated / membership.updated | Sync subscription and entitlement; grant idempotent period allowance. |
| membership.deactivated | Revoke entitlement; clear scheduled-cancellation flag. |
| membership.cancel_at_period_end_changed | Persist scheduled cancellation date/flag; access stays active until deactivation. |
| refund.created / refund.updated | Process successful refund, reverse/adjust ledger and credit/entitlement state idempotently. |
| dispute.created / dispute.updated | Mark paid order disputed and suspend active subscription entitlement. |
| resolution_center_case.created / resolution_center_case.updated | Persist case and maintain disputed/suspended state. |
| resolution_center_case.decided | Restore eligible merchant-win/withdrawn cases or await refund processing for customer-win cases. |
| payout.created / payout.updated / payout.reversed | Track provider payout lifecycle for reconciliation. |

Do not subscribe to dispute_alert.created, payment.created, payment.pending, payment.authorized, membership.trial_ending_soon or invoice events as required integration events yet; they are not currently consumed. Unknown event types are not a substitute for processing.

## Sandbox acceptance sequence

1. Confirm account and every variant ID are sandbox resources; verify recurring variants are recurring plans.
2. Configure the HTTPS staging webhook endpoint and subscribe only to supported events. Record test-delivery timestamps and failures.
3. Create a subscription checkout twice with the same idempotency key. Confirm one local order/checkout and a stable URL.
4. Complete a sandbox subscription payment. Verify one paid order, balanced ledger posting, subscription row and active entitlement.
5. Send scheduled-cancellation on/off events. Verify cancel_at_period_end and cancels_at update while entitlement stays active; then verify deactivation makes it inactive.
6. Exercise requires-action, failed and canceled payment paths. Verify no revenue ledger entry for unsuccessful payment.
7. Purchase AI credits. Verify source, units, balance, cost/ledger separation and duplicate-webhook idempotency.
8. Exercise full and partial refunds. Verify proportional credit reversal, subscription entitlement state and balanced ledger reversal/adjustment.
9. Open a resolution-center case. Verify disputed order and suspended entitlement. Test merchant win/withdrawal and customer win with refund; verify case, entitlement and ledger results.
10. Exercise payout created/updated/reversed events. Reconcile against sandbox payout evidence; allocate only through the approved finance-operator workflow.
11. Replay duplicate events and deliver events in alternate order. Verify no duplicate revenue, credit lots, refunds, entitlements or payout allocations.
12. Export the workspace and verify billing/entitlement records are included without secrets or credentials.

## Hard release gates

- Sandbox acceptance must retain request/event IDs, webhook receipts, ledger verification and entitlement/credit assertions.
- Never store API keys or webhook secrets in repository files, logs, Dropbox documents or screenshots.
- Keep WHOP_ENVIRONMENT=sandbox; checkout adapter rejects production mode.
- This checklist does not authorize live payment movement, production checkout, beta launch or provider activation.
- Arena AI remains disabled until privacy terms and model-level provider-usage attribution are independently verified.
