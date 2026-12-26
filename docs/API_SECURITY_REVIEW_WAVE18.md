# MiFounders API security review — wave 18

**Review baseline:** `mifounders/wave17-screen-traceability-register` at `96e287e2da4046bf3f31ee8e743cdc9f1ad639b5`  
**Scope:** source-level review of selected routes that do not directly call `member_workspace`, the shared finance-operator boundary, worker/job persistence, AI dispatch gates, and relevant tests.  
**Status:** partial handler review; not a security certification or penetration test.

## Executive result

The first-pass inventory has 174 routes. The 20 state-changing routes without a direct `member_workspace` call are not all unauthenticated: they fall into identity/session operations, internal worker-token operations, invitation actions bound to the invited email, organization membership operations with explicit membership/role SQL, workspace creation requiring an owner/admin membership, and global finance-operator operations.

This review did not establish a confirmed cross-tenant data disclosure in the selected handlers. It did identify governance and auditability gaps around the global finance-operator credential and AI model-catalog administration that should be resolved before any provider activation.

## Confirmed source controls

### Identity and organization

- `accept_workspace_invitation` requires a verified email, exact match to the invitation email, a pending/unexpired invitation, and a conditional update before inserting membership. It writes an audit event.
- `decline_workspace_invitation` similarly binds the action to the invitation email and conditionally changes only a pending/unexpired invitation; it writes an audit event.
- `transfer_organization_ownership` reads the caller's membership in the requested organization, requires role `owner`, verifies the target is already a member, and updates both roles scoped by organization and user IDs. It writes an ownership-transfer audit event.
- `leave_organization` operates on the caller's own membership, prevents the current owner from leaving before transfer, removes that user's team assignments within the organization, writes audit events, and revokes sessions if the user leaves their last organization.
- `create_workspace` requires an owner/admin membership and creates the workspace under an organization selected from the caller's memberships.

### Internal worker and job store

- `require_worker` fails closed unless a worker token of at least 32 characters and a worker ID are configured; the presented token is compared with `hmac.compare_digest`.
- Worker claim/complete operations pass both `workspace_id` and `job_id` to storage functions. The inspected store queries and updates jobs using both values.
- Job creation verifies that the requesting user is a member of the target workspace.
- Job completion requires the matching worker to hold an unexpired lease; parent completion waits for required child jobs and records lifecycle events.
- The model tool executor requires a running job, an independent approval decision, a reviewer identity, an active agent, matching agent/spec versions, and an allowed capability/action/data-scope combination.

### AI provider dispatch

- `MIFOUNDERS_AI_ENABLED` defaults to `false` in the shared gateway settings.
- The metered agent gateway refuses execution unless the gateway is enabled and fully configured.
- Before dispatch, it checks the configured model against the enabled MiFounders model catalog and reserves budget/credits through the authoritative meter. The dispatch claim prevents a retry from issuing a second provider request.
- The gateway's model response is not itself allowed to execute tools; tool execution is a separate approved-job path.
- This is MiFounders' LiteLLM-compatible gateway path; it is not evidence that the Arena AI API is integrated or approved.

## Findings requiring follow-up

### SEC-18-01 — Global finance-operator credential has weak attribution and incomplete audit evidence

**Severity:** High governance/control gap; exploitability depends on secret handling.

`require_finance_operator` accepts a shared `X-Mifounders-Finance-Admin` secret, checks a minimum configured key length of 32 characters, and uses constant-time comparison. It returns `MIFOUNDERS_FINANCE_ADMIN_USER_ID` only when configured; otherwise it returns `None`. The AI model registration, price-version, model-enable, and platform-budget handlers do not write explicit audit events in their handler bodies. The payout-reconciliation handler also does not write an explicit audit event.

**Risk:** A shared global secret is difficult to attribute to an individual operator, and sensitive changes to provider/model pricing, model availability, platform budgets, or payout reconciliation may lack a durable actor-linked audit record. The payout-allocation path does require a configured operator user and posts ledger entries, but that does not close the audit gap for the other actions.

**Required remediation before operational use:**
1. Replace or wrap the shared key with named, revocable operator identities and a managed secret-rotation procedure.
2. Require an authenticated operator identity for every privileged mutation; fail closed when the actor identity is missing.
3. Emit immutable audit events for model registration, price changes, model enable/disable, budget changes, payout reconciliation, and payout allocation.
4. Add negative tests for missing/incorrect credentials and actor attribution, plus positive tests proving each mutation produces the expected audit event.
5. Document emergency rotation and access review.

### SEC-18-02 — Model enablement has no explicit privacy-policy approval state

**Severity:** High release gate; execution is currently separately disabled by default.

The model-enable handler requires a current price version and the global finance-operator key, then changes the catalog status to `enabled`. The runtime has a separate `MIFOUNDERS_AI_ENABLED=false` default and checks that the configured alias matches an enabled catalog entry. The reviewed enable handler does not itself require a recorded privacy review, data-processing approval, or provider-specific release authorization.

**Risk:** If the global runtime switch and model configuration are later enabled, catalog enablement alone is not evidence that the provider's privacy terms, data handling, retention, and actual model-level cost attribution have been approved.

**Required remediation before any provider activation:**
1. Keep `MIFOUNDERS_AI_ENABLED=false` and provider credentials absent until the user-approved privacy and cost gates are met.
2. Add explicit provider/model release states for privacy review, data residency/retention review, price-source verification, and model-level cost-attribution acceptance.
3. Require those states before a model can be enabled for dispatch.
4. Add tests proving an unapproved provider/model cannot dispatch even when a current price and operator credential exist.
5. Keep Arena AI execution separately disabled until its terms and per-model attribution are verified.

### SEC-18-03 — Workspace creation silently chooses the first administrator organization

**Severity:** Medium product/authorization clarity issue; no cross-tenant exploit established.

`create_workspace` selects the first organization in which the caller is owner/admin, ordered by organization ID, because the request does not identify an organization. This is authorization-checked, but users who administer multiple organizations cannot choose the intended parent organization.

**Required remediation:** Accept an explicit organization ID and verify owner/admin membership for that exact organization; add a test proving a user with multiple organizations can only create the workspace under the selected authorized organization.

## Evidence and test coverage notes

- The existing application test suite contains an ownership-transfer scenario that checks non-owner denial, successful transfer, resulting roles, owner-leave protection, session revocation, and the ownership audit event.
- The AI model gateway tests verify the gateway is closed by default.
- The app tests exercise the general AI gateway opt-in/disabled-by-default behavior and server-side quota checks.
- Whop adapter tests verify the official webhook verifier receives the raw body/headers and that production checkout is refused by the sandbox-only adapter.
- The reviewed test scan did not establish complete endpoint-level negative coverage for every finance-operator mutation or privacy-approval gating. Do not infer coverage from the existence of related service tests.

## Remaining route-level audit

The full 174-route review remains open. For each route, the next pass must verify the actual helper call chain, SQL tenant predicates, object ownership, role/capability policy, audit transaction boundary, idempotency, approval binding, and negative tests. Direct text counts in the route inventory are triage indicators only.

**Release gate:** no production deployment, live payment movement, live provider dispatch, or Arena AI execution is authorized by this review.