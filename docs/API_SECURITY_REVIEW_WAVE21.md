# MiFounders API security review — wave 21 follow-up

**Baseline:** current MiFounders source line through Wave 26 (f2d060e44225ba4e7d1e5f8dc5ac77fe5fda6c9d).  
**Route inventory:** 176 routes, including the two model privacy approval routes registered as API-175 and API-176.  
**Status:** source-level follow-up; partial route review, not a penetration test, independent security assessment or certification.

## Changes since the Wave 18 review

- Workspace creation now accepts an explicit organization_id when the user administers multiple organizations and checks owner/admin membership for that exact organization (PR #35).
- Global finance-operator mutations now require a configured named operator user who exists and is an organization owner/admin; model registration/pricing/enablement, platform budget and payout allocation paths write actor-linked audit events (PR #36).
- Model enablement now requires a current price and a model-specific privacy/provider-usage approval. Approval records capture HTTPS terms URL/version, retention, residency, training-use choice, subprocessor review and provider-usage attribution evidence; revocation disables the model in the same transaction (PR #37).
- API-175 and API-176 are now included in docs/API_ROUTE_INVENTORY.csv. Both are privileged global finance-operator endpoints, not workspace-member endpoints. Their security boundary is the finance operator dependency plus named actor validation and helper-based audit.

## Model privacy approval route controls

### API-175 — create/supersede model privacy approval

POST /api/admin/ai/models/{model_id}/privacy-approvals

- Requires Depends(require_finance_operator).
- finance_operator_audit fails closed unless the configured operator user exists and has owner/admin membership in an organization.
- Requires an HTTPS terms URL, bounded terms version, retention policy, residency region, explicit training-use choice, positive subprocessor-review attestation, provider_usage attribution method and evidence reference.
- Locks the model catalog row before superseding earlier approved records and inserting the new version.
- Records actor-linked audit evidence for supersession and approval.
- The operator's submitted evidence is an attestation. The application does not independently fetch or validate provider terms, residency, retention or the truth of the usage-attribution evidence.

### API-176 — revoke model privacy approval

POST /api/admin/ai/models/{model_id}/privacy-approvals/{approval_id}/revoke

- Requires the same finance-operator and named-actor checks.
- Locks the model row first, then the selected active approval row.
- Revokes the approval, disables the model if enabled, and records an actor-linked audit event in the same transaction.
- A missing, already revoked or wrong-model approval is not accepted.

## Wave 26 concurrency finding and remediation

The follow-up identified a race in the original approval workflow: enablement could read an active approval, revocation could revoke it and disable the model, then the stale enable transaction could set the model back to enabled.

PR #42 serializes price changes, approval supersession, enablement and revocation by locking the model catalog row first. Enable/revoke then lock the relevant approval row. All these operations follow the same model-first order. This makes the outcomes deterministic:

1. If enablement obtains the model lock first, it can enable using the active approval; a later revoke obtains the lock and disables the model.
2. If revocation obtains the lock first, enablement waits, then sees no active approval and fails closed.
3. Approval supersession and price updates also serialize on the same model row, preventing stale enablement from racing those mutations.

A PostgreSQL row-lock regression test and a deterministic PostgreSQL concurrency test are added. The concurrency test holds the enable transaction after it acquires the model lock, starts a revoke request, verifies revoke cannot pass the lock, then verifies the final state is disabled with the approval revoked. Exact-head full CI is still required before treating the change as validated.

## Current route-level triage

A source scan of the current application found 176 registered routes, 109 state-changing routes, and 27 state-changing routes without a direct member_workspace call. That is a triage count, not an authorization failure count. The no-direct-membership group includes public identity/token flows, authenticated self-service session and invitation actions, organization membership operations, internal worker endpoints, signed Whop webhooks, and global finance-operator operations. Each still requires helper/SQL-level review.

The 174-route Wave 17 inventory is now extended with API-175 and API-176. Existing route evidence and test links remain a first-pass map, not proof that every helper, SQL predicate, role boundary, transaction boundary, replay condition and negative test has been independently verified.

## Remaining work

- Complete handler-by-handler review of all 176 routes, including helper call chains, SQL tenant predicates, object ownership, role/capability boundaries, audit transaction boundaries, idempotency and negative tests.
- Review all global finance-operator endpoints and payout reconciliation for consistent named actor attribution, audit evidence and secret rotation/access review.
- Add deterministic PostgreSQL concurrency coverage for price-update-versus-enable and approval-supersession-versus-enable, beyond the completed enable-versus-revoke race test.
- Independently review actual provider terms, data processing, residency/retention, subprocessors and model-level raw usage attribution. A stored operator attestation is not that review.
- Keep MIFOUNDERS_AI_ENABLED=false, model dispatch disabled, and Arena AI disabled until all user-approved privacy, cost and release gates are satisfied.

## Release boundary

This review does not authorize a staging deployment, beta invitation, production release, payment movement, live provider dispatch or Arena AI execution. PRs remain draft and unmerged.
