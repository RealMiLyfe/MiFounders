# Whop sandbox acceptance checklist — Wave 43

**Current state:** sandbox adapter and mocked webhook lifecycle tests exist; no real sandbox checkout or webhook acceptance has been performed. Production checkout remains blocked.

## Configuration preflight

Set these values only in the staging secret manager/environment, never in Git or chat:

- `WHOP_ENVIRONMENT=sandbox`
- `WHOP_API_KEY`
- `WHOP_WEBHOOK_SECRET`
- `WHOP_ACCOUNT_ID`
- `MIFOUNDERS_PUBLIC_BASE_URL` — public HTTPS staging URL
- `WHOP_API_VERSION_DATE=2026-12-23`
- `WHOP_VARIANT_FOUNDER_MONTHLY`
- `WHOP_VARIANT_PROFESSIONAL_MONTHLY`
- `WHOP_VARIANT_BUSINESS_MONTHLY`
- `WHOP_VARIANT_AI_CREDITS_SMALL`, `WHOP_VARIANT_AI_CREDITS_MEDIUM`, `WHOP_VARIANT_AI_CREDITS_LARGE`
- `WHOP_VARIANT_SERVICE`
- Positive integer `WHOP_CREDITS_SMALL_UNITS`, `WHOP_CREDITS_MEDIUM_UNITS`, `WHOP_CREDITS_LARGE_UNITS`

Run:

```bash
python scripts/whop_sandbox_preflight.py
```

The preflight makes no network requests and never prints secret values. A `READY` result only means the configuration is present; it does not prove that credentials, variants, checkout, webhooks or ledger settlement work.

## Webhook events currently processed

Subscribe the sandbox endpoint only to events that the current handler processes:

| Event | MiFounders behavior |
|---|---|
| `payment.succeeded` | Mark order paid; post ledger; grant credit lots when applicable. |
| `payment.failed` | Mark unpaid checkout failed. |
| `payment.requires_action` | Mark order as requiring buyer action. |
| `payment.canceled` | Mark unpaid checkout failed with `payment_canceled`; no ledger post. |
| `membership.activated` / `membership.updated` | Sync subscription and entitlement; grant idempotent period allowance. |
| `membership.deactivated` | Revoke entitlement; clear scheduled-cancellation flag. |
| `membership.cancel_at_period_end_changed` | Persist scheduled cancellation date/flag; access stays active until deactivation. |
| `refund.created` / `refund.updated` | Process successful refund, reverse/adjust ledger and credit/entitlement state idempotently. |
| `dispute.created` / `dispute.updated` | Mark paid order disputed and suspend active subscription entitlement. |
| `resolution_center_case.created` / `resolution_center_case.updated` | Persist case and maintain disputed/suspended state. |
| `resolution_center_case.decided` | Restore eligible merchant-win/withdrawn cases or await refund processing for customer-win cases. |
| `payout.created` / `payout.updated` / `payout.reversed` | Track provider payout lifecycle for reconciliation. |

Do not subscribe to `dispute_alert.created`, `payment.created`, `payment.pending`, `payment.authorized`, `membership.trial_ending_soon` or invoice events as required integration events yet; those are not currently consumed by the MiFounders billing handler. Unknown event types are not a substitute for processing.

## Sandbox acceptance sequence

1. Confirm the account and every variant ID are sandbox resources; verify recurring variants are configured as recurring plans.
2. Configure the webhook URL to the HTTPS staging endpoint and subscribe only to the supported events above. Record the webhook's successful test-delivery timestamp and delivery failures.
3. Create a subscription checkout twice with the same idempotency key. Confirm one local order/checkout and a stable returned URL.
4. Complete a sandbox subscription payment. Verify one paid order, balanced ledger posting, subscription row and active entitlement.
5. Send a scheduled cancellation on/off event. Verify `cancel_at_period_end` and `cancels_at` update while entitlement remains active; then verify deactivation makes it inactive.
6. Exercise payment requires-action, failed and canceled paths. Verify no revenue ledger entry is posted for unsuccessful payment.
7. Purchase AI credits. Verify credit lot source, units, balance, cost/ledger separation and duplicate webhook idempotency.
8. Exercise full and partial refunds. Verify proportional credit reversal, subscription entitlement state and balanced ledger reversal/adjustment.
9. Open a resolution-center case. Verify order becomes disputed and active subscription entitlement is suspended. Test merchant win/withdrawal and customer win with merchant refund; verify the case record, entitlement restoration or refund ledger result.
10. Exercise payout created/updated/reversed events. Reconcile against actual sandbox payout/bank evidence; allocate only through the approved finance-operator workflow.
11. Replay duplicate events and deliver events in alternate order. Verify no duplicate revenue, credit lots, refunds, entitlements or payout allocations.
12. Export the workspace and verify billing/entitlement records are included without secrets or provider credentials.

## Hard release gates

- Sandbox acceptance must include retained request/event IDs, webhook delivery receipts, ledger verification and entitlement/credit assertions.
- Do not store API keys or webhook secrets in repository files, logs, Dropbox documents or screenshots.
- Keep `WHOP_ENVIRONMENT=sandbox`; the checkout adapter rejects production mode.
- No live payment movement, production checkout, beta launch or provider activation is authorized by this checklist.
- Arena AI remains disabled until privacy terms and model-level provider-usage attribution are independently verified.
