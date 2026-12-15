# MiFounders staging and controlled-beta release gates

This runbook applies only to the standalone MiFounders application. It does not authorize a MiLyfe deployment or any production money movement.

## Staging release sequence

1. Select a container host that supports two long-running services (API and worker), managed PostgreSQL, private service networking, HTTPS termination, persistent secrets, backups, and deploy rollback. Vercel alone is not the worker host for this architecture.
2. Configure a dedicated staging PostgreSQL database and a unique staging-only MIFOUNDERS_SECRET_KEY.
3. Set MIFOUNDERS_ENV=staging, an exact HTTPS MIFOUNDERS_PUBLIC_BASE_URL, and MIFOUNDERS_COOKIE_SECURE=true.
4. Run the application and worker preflight independently:
   - python -m app.staging_preflight
   - python -m app.staging_preflight --worker
5. Keep model execution disabled until a server-side LiteLLM endpoint, provider key, enabled MiFounders catalog entry, current price version, and both workspace/platform budgets are verified. If staging AI is enabled, also require MIFOUNDERS_AI_STAGING_APPROVED=true after that review; both staging preflight and the runtime gateway reject an unapproved enablement.
6. Keep Whop in sandbox. Production checkout remains locked.
7. Validate the Compose deployment contract with `docker compose --env-file .env.staging -f compose.yaml config`, build the API/worker image, and run both fail-closed preflight commands. Deploy the exact reviewed commit only after the host and all secrets are configured; then run browser + SMTP capture, PostgreSQL migration/integration, worker lease/recovery, auth/session, tenant-isolation, and finance reconciliation smoke tests against staging.
8. Verify logs, error reporting, database backup/restore, migration rollback/forward strategy, and a named incident owner before accepting beta users.

## Security gates

- No provider or Whop secrets in source, browser bundles, preview logs, or test artifacts.
- Least-privilege database role for the app and a separate restricted role for migrations/operations.
- Workspace membership and server-side authorization checked on every protected operation; never trust user-editable profile metadata for authorization.
- Rate limits and abuse controls on auth, AI dispatch, billing checkout, and webhooks.
- CSRF/session cookie protections, HTTPS-only origin, secure cookie flags, and bounded session lifetimes.
- AI budget reservation and prepaid-credit reservation happen before provider dispatch; usage settlement and provider expense posting use the existing FIN-2/FIN-3 meter and finance ledger.
- Uncertain provider outcomes remain held for reconciliation; never auto-refund an uncertain provider request.
- Human approval remains required for write-capable agent tools. No shell, arbitrary Python, unrestricted HTTP, outbound email, CRM outreach, publishing, payments, or permission mutation is available to agents.
- Dependency audit must pass; GitHub secret scanning/Dependabot and branch protection must be enabled and reviewed by the repository owner.
- Verify backup restore and inspect audit/event-chain integrity before any cohort is invited.

## Controlled beta admission

Beta is not open until all gates above are signed off. Staging enforces MIFOUNDERS_BETA_INVITE_ONLY=true; registration is denied unless the normalized email appears in MIFOUNDERS_BETA_ALLOWED_EMAILS. An empty allowlist closes all new registrations. Start with an explicitly invited, capped cohort and staged feature flags. Keep AI provider access and Whop checkout disabled by default; enable only for approved staging test accounts after budget ceilings and sandbox reconciliation pass. No unattended external side effects or real-money payouts during the initial beta.

## Rollback and stop conditions

Immediately pause invitations and disable AI dispatch if there is an unbounded spend path, ledger imbalance, duplicate provider dispatch, unexplained credit-balance drift, tenant-boundary failure, credential exposure, failed backup restore, or unresolved webhook/refund discrepancy. Preserve logs and financial audit records; do not delete or rewrite ledger history.


## Subscription allowance and credit policy

- Plan allowance units are configured per monthly product using MIFOUNDERS_AI_ALLOWANCE_FOUNDER_MONTHLY_MICRO_USD, MIFOUNDERS_AI_ALLOWANCE_PROFESSIONAL_MONTHLY_MICRO_USD, and MIFOUNDERS_AI_ALLOWANCE_BUSINESS_MONTHLY_MICRO_USD. An unset/zero value grants nothing; do not guess a commercial allowance.
- Each subscription grant is idempotent per membership and billing-period start. The handler accepts Whop's current_period_start/current_period_end fields and legacy renewal_period_start/renewal_period_end fields; the lot expires at the provider-reported period end. Replayed membership events do not double-grant.
- Purchased credit lots do not expire by default. If counsel approves a purchase expiry policy, configure MIFOUNDERS_AI_PURCHASE_CREDIT_EXPIRY_DAYS (0 means no expiry; supported range 1–3650).
- Credit reservation allocates from earliest-expiring eligible lots first. Unused reservation amounts return to the original lot only while that lot is active and unexpired; uncertain provider outcomes remain reserved for reconciliation.
- A purchase refund reverses only unspent credits from the source purchase lot (legacy lots are a compatibility fallback). If the customer has already consumed or reserved more credits than remain available, the order is marked reconciliation_required rather than allowing a negative balance.
- A full subscription refund revokes unused allowance lots. If any allowance from that membership was already used or reserved, the order is marked reconciliation_required for manual financial review. Partial subscription refunds are also held for manual review until a proration rule is approved.
- The aggregate ai_credit_accounts balance remains the compatibility/API balance; source lots and immutable lot events explain grants, allocations, expiry, release, and reversal. Do not mutate the financial meter or journal to create a second accounting authority.
