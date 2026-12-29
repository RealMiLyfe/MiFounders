# API security traceability — initial source pass

**Source:** `app/main.py` at PR #31 source head `1a793b4bc3faf5f177101b7043c1e2c6a2f5c6b1`.  
**Route inventory:** `docs/API_ROUTE_INVENTORY.csv`.  
**Purpose:** identify where deeper authorization, tenancy, audit, idempotency and approval verification must focus. This is a source-inspection index, not an independent security certification.

## Inventory counts

- 174 route decorators and 174 handler names/signatures.
- 164 handlers declare a direct FastAPI `Depends(...)` dependency.
- 10 handlers have no direct `Depends(...)`; each was inspected and classified as static shell/account-action, liveness/readiness, public registration/login, single-use token verification/password reset, or signed Whop webhook.
- 132 handlers directly call `member_workspace(...)`, the helper that resolves the workspace through the caller's organization membership and returns 404 when no membership is found.
- 75 handlers directly call `owner_required(...)`; the helper permits only owner/admin.
- 10 handlers directly call `editor_required(...)`; the helper rejects viewer writes.
- 84 handlers directly call `audit(...)`.
- 12 handlers reference idempotency header/key handling.
- 32 handlers reference approval lifecycle behavior.
- 149 handlers reference workspace or organization context in their signature/body.

## Shared controls confirmed in source

- `get_user` authenticates the session/bearer token. Cookie-authenticated state-changing requests require a CSRF token and enforce origin / cross-site checks.
- `member_workspace` joins workspace to organization membership for the requesting user; absent membership returns 404.
- `owner_required` restricts sensitive actions to owner/admin.
- `editor_required` prevents viewer writes.
- `audit` persists an audit event and enqueues the corresponding audit outbox event.
- Whop webhook handler verifies the signed payload before processing; deduplication and ledger behavior have named automated tests.

## Interpretation

The counts above are direct textual references in route handlers only. They do **not** establish that all other handlers are insecure or that the referenced controls are sufficient. Some routes are intentionally user-scoped or organization-scoped, some call shared helpers indirectly, and some use direct SQL predicates. A route may also have additional policy checks in imported services, database constraints or middleware that this pass did not inspect.

The CSV deliberately leaves screen links and exact authorization/test evidence blank unless verified. Path-based domain labels are candidates, not ownership decisions.

## Required next audit pass

1. For each route, inspect the full handler and every authorization helper it calls. Confirm workspace/org scoping, role/capability checks, object ownership, and 404/403 behavior for cross-tenant access.
2. For every mutation, inspect audit event content, transaction boundaries, idempotency/replay behavior, approval binding, and failure/retry semantics.
3. Map route-level tests to the exact handler and include negative tests (outsider, viewer, wrong workspace, self-review, expired/replayed request).
4. Inspect SQL statements for workspace predicates and verify the corresponding schema constraints/indexes on both SQLite and PostgreSQL.
5. Do not infer browser UI completion from API tests. Screen-level empty/error/loading/responsive/keyboard/screen-reader acceptance remains a separate requirement.
