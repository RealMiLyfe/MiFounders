# MiFounders API security review — wave 21 follow-up

**Baseline:** current MiFounders source line through Wave 26 (9f30f3b801b00cabcda463a59a184798bd1601a3).  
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


## Internal worker endpoint authentication evidence

The four internal worker routes (API-046 through API-049) declare `Depends(require_worker)`. The helper fails closed with 503 when the worker token is missing/too short or the configured worker ID is absent, and returns 401 for a missing or non-matching presented token using constant-time comparison. The new `test_internal_worker_routes_fail_closed_without_valid_shared_token` exercises missing and incorrect tokens against delegate/claim/complete/fail, then checks unconfigured-token and missing-worker-ID failures. It verifies no parent job state or child relation is changed by rejected requests.

This adds negative authentication evidence, not a complete worker security certification. Secret-manager storage, rotation/revocation, worker identity lifecycle, network isolation, token exposure in logs and operational access review remain open.

## Finance operator budget audit coverage

API-161 (`POST /api/admin/ai/platform-budgets`) now has an explicit negative/positive regression test. Without `MIFOUNDERS_FINANCE_ADMIN_USER_ID`, the handler returns 503 and the attempted budget upsert is rolled back; with a valid existing owner/admin actor, the budget is written and an actor-linked `finance.ai_platform_budget_updated` audit event is recorded. The route inventory now links this test to API-161.

The inventory's previously blank test-evidence fields for authenticated verification request, logout/session rotation/revocation, invitation accept/decline, organization transfer/leave, workspace creation, model registration/pricing/enablement and payout reconciliation/allocation have also been backfilled to the corresponding existing regression tests. This is evidence mapping only; it does not replace handler/helper/SQL review or independent authorization testing.

## Workspace finance and AI budget API regression coverage

The API inventory now maps the workspace financial account/journal lifecycle (API-150 through API-154) to a new owner-scoped integration test that creates accounts, posts a balanced journal entry, lists it, verifies the finance audit chain, reverses it, verifies the reversed state, and rejects a foreign workspace. Workspace AI budget create/list and usage visibility (API-155 through API-157) are mapped to a new test that verifies budget persistence, audit event, empty usage response and workspace isolation. These tests add route-level evidence but do not replace full object-ownership and role-negative coverage for every handler.

## Agent tool proposal API boundary

API-042 (`POST /api/agent-tools/jobs`) now has a route-level integration test. An operations agent with the explicit task-creation capability can propose a job, but the response remains `awaiting_approval`, `approval_required=true` and `execution_enabled=false`; no task is created. A people agent without that capability receives 403, unlisted arguments receive 422, and a foreign workspace receives 404. The test maps to API-042. This confirms proposal-only behavior; actual approved execution remains governed by the separate worker/approval path.

## Agent job approval API boundary

API-045 (`POST /api/agent-jobs/{job_id}/review`) now has a route-level integration test with two users in one workspace organization. The requester is denied self-approval (403); a distinct organization admin can approve the queued job, but the response explicitly keeps execution disabled and records the reviewer identity in the audit event. This tests the human approval boundary independently from the worker execution endpoint.

## Wave 33 route test-evidence backfill

The 176-route inventory now has at least one named regression test mapped to every one of the 109 state-changing routes (zero mutating routes with blank test evidence). The backfill covers the twelve-division workflow entry point, Automation Engine lifecycle, legal holds/retention, job cancellation/review, invitations and membership, business/venture/campaign/team/contact/opportunity/project/SOP/task lifecycles, agent-specification and approval workflows, finance and AI budgets, billing checkout, revenue events and payout reconciliation.

The remaining 59 routes without a test-evidence mapping are read/list/summary/catalog/health/visibility endpoints. They still require mapping or an explicit rationale for why direct route tests are unnecessary. A mapped test name is not proof that every branch, tenant boundary, role denial, malformed payload, SQL predicate or race condition is covered. The route inventory status remains `tested_with_gaps`, not accepted/certified.

Two previously unmapped mutation routes received additional evidence in this wave: API-072 milestone deletion is covered by the milestone lifecycle test (including cross-workspace denial), and API-116 SOP archive is now tested both while publication review is pending (409) and after independent publication (success).

## Wave 33 complete route-to-test traceability

The inventory now contains all 176 current FastAPI routes and every route has at least one mapped test or controlled browser-smoke reference. The map includes 109 state-changing routes and 67 read/list/health/catalog/summary routes. The references resolve to 181 named regression tests across the app, planning, finance, worker, tool, revenue, Whop and staging test modules, plus the controlled browser account-flow smoke script.

All 176 rows remain classified `tested_with_gaps`. This milestone means every route has a traceable test reference; it does not mean each route has exhaustive positive/negative branch coverage, independently reviewed SQL predicates, concurrency proof, accessibility acceptance or security certification. The Wave 28 validator is strengthened to fail CI if any route lacks a mapped test-evidence field, in addition to route/method/ID drift.

## Runtime privacy approval enforcement for both provider dispatch paths

Wave 37 adds defense-in-depth at the dispatch boundary. Both planning-preview dispatch and approved-agent model execution now call the shared `lock_model_for_dispatch` helper inside the same transaction that reserves budgets/credits and claims the idempotent dispatch. On PostgreSQL it locks the model catalog row first and the active approval row second, matching the model-first order used by price updates, approval supersession, enablement and revocation.

The helper requires:
- the configured model alias to match an enabled model-catalog entry;
- a current model-specific approval with an HTTPS terms URL, terms version, retention policy, residency region and explicit training-use choice;
- a positive subprocessor-review attestation;
- `provider_usage` attribution and a non-empty evidence reference.

This prevents a stale/incorrectly enabled catalog row from being enough to dispatch when the active privacy approval is missing or revoked. New planning and agent gateway tests prove a revoked approval blocks both paths before reservation and before any HTTP client call. It does not independently verify the provider's terms or prove that the stored evidence reference is accurate; those remain manual release gates. The provider kill switch remains off.

## PostgreSQL dispatch-claim versus privacy-revocation race

Wave 38 adds a PostgreSQL-only deterministic concurrency test. A dispatch claim acquires the shared model/approval row locks and holds them; a concurrent privacy revocation is observed attempting the same model lock and is proven not to complete until the dispatch claim transaction releases it. The revocation then completes and leaves the model disabled and approval revoked. The test does not call a provider; it verifies the linearization point and lock order.
