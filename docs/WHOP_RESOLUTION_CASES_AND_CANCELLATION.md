# Whop Resolution Cases and Subscription Cancellation State

## Scope

This change adds durable workspace-scoped records for Whop resolution-center cases and scheduled membership cancellation. It does not enable production checkout, production webhooks, payouts, or live money movement. Whop remains sandbox-only until the separate sandbox acceptance gates pass.

## Resolution-center events

Handled event types:
- `dispute.created`
- `dispute.updated`
- `resolution_center_case.created`
- `resolution_center_case.updated`
- `resolution_center_case.decided`

The handler locates the associated workspace order through the Whop payment ID. Dispute/open-case events move a paid order to `disputed` and suspend an active membership entitlement. Resolution-center case records preserve case ID, order/payment/membership references, outcome, refund classification, status, reason, amount/currency, opened/closed timestamps, and the last provider event ID.

A merchant win or withdrawal with no refund/platform refund restores the order to paid and restores the entitlement only when the underlying subscription is still active or trialing. Other outcomes leave the order disputed and entitlement suspended until the refund/reconciliation event resolves the financial state. The webhook event store remains the primary event-idempotency boundary; case upserts are idempotent by case ID.

## Scheduled cancellation

Handled event type:
- `membership.cancel_at_period_end_changed`

The new `billing_subscription_cancellation_state` table stores the membership ID, cancellation flag, scheduled cancellation timestamp, and update time. A scheduled cancellation does not deactivate the entitlement early. The entitlement remains active until Whop sends the deactivation/cancelled state. Membership activated/updated/deactivated events also synchronize the cancellation flag; deactivation or cancelled/expired status clears it.

The entitlements API exposes `cancel_at_period_end` and `cancels_at` alongside the existing entitlement status.

## Canceled checkout

`payment.canceled` is handled as a failed unpaid checkout with a stable `payment_canceled` failure code. It does not reverse a paid order or perform a refund.

## Data export

Resolution cases and cancellation state are included in Workspace Export v2. Provider-global webhook payloads remain excluded from workspace exports to prevent cross-workspace disclosure.

## Tests

The browser-independent webhook tests cover merchant-win restoration, customer-win/refund ordering, scheduled cancellation preserving entitlement until deactivation, and canceled unpaid checkout. Export assertions verify the new resolution/cancellation records are included. These tests use mocked webhook verification and do not contact Whop or move money.
