# v0.2 follow-up validation (unreleased working tree)

**Run date:** 2026-12-08 (America/New_York)  
**Status:** Validation of the unreleased working tree after account email flows and organization invitations. This is not a release report; the v0.2.0 ZIP and Git bundle remain the earlier `bb8c2d9` snapshot.

## Results

| Check | Result |
|---|---|
| SQLite test suite | 18 passed; one upstream Starlette/AnyIO `BlockingPortal` deprecation warning |
| PostgreSQL 17.12, non-superuser database owner | 18 passed; same warning |
| PostgreSQL 17.12, superuser | 18 passed; same warning |
| `node --check app/static/app.js` | Passed |
| `node --check app/static/account-action.js` | Passed |
| `python -m compileall -q app tests scripts` | Passed |
| `git diff --check` | Passed |
| YAML parse: `compose.yaml`, `.github/workflows/tests.yml` | Passed syntax parse; does not execute Docker or GitHub Actions |
| Upgrade migration from v0.2 state through 0004 | Passed on SQLite and PostgreSQL 17.12 as both non-superuser database owner and superuser |
| Browser + controlled SMTP smoke: `python scripts/controlled_account_flow_smoke.py` | Passed in Chromium: registration, verification gate and one-time link; reset request/link, password change, session revocation, re-login and change notice; governance roster role change/removal; owner invitation creation, local notice, invitee registration/email verification, and verified acceptance resulting in workspace access. SMTP was captured locally; no email left the machine. |
| HTTP smoke: `/`, `/account-action`, static JS/CSS, `/health` | All returned HTTP 200; account-action headers included `Referrer-Policy: no-referrer` and `Cache-Control: no-store` |

The PostgreSQL tests used local databases on `127.0.0.1:55432`. The test suite creates isolated schemas, applies migrations through `0004_organization_invitations.sql`, and runs API checks within each schema.

## Email flow coverage

Automated tests cover migration tracking, verification gating and one-time token use, hashed token persistence, generic password-reset responses, password change and session revocation, account-action response headers, and rejection of unsafe/incomplete production SMTP configuration. Mail sending is stubbed in these tests; no message was sent to a real mailbox.

Organization tests cover workspace-scoped rosters, owner/admin authorization, protected owner roles, audited role updates/removal, and loss of access after removal. Invitation tests cover expiry data creation, role boundaries, duplicate invitations, unverified and mismatched-email rejection, acceptance, decline, revocation, repeat requests and audit records. The Chromium smoke exercised the roster and role/removal controls, invitation creation, local notification, and verified recipient acceptance through the governance UI.

## Not verified / limitations

- SMTP provider connection, deliverability, real mailbox link behavior, public DNS/HTTPS, and production-secret injection were not tested. The controlled SMTP sink verifies app-level sends only.
- Docker Compose/container build, cloud/Vercel deployment, reverse proxy/TLS configuration, database backups/restores, cross-browser/accessibility coverage, concurrency/load, and independent security review remain unverified.
- The new GitHub Actions workflow has been committed only to the working tree and has not run on GitHub.
- No MFA/SSO, PostgreSQL RLS, AI/model calls, external integrations, or agent execution are provided.
- Do not treat these results as a v0.2 release, completion of the v0.2 milestone, or production-readiness evidence.

## Later working-tree continuation evidence (2026-12-08)

This addendum supersedes the **current working-tree** test/browser/migration counts above; it does not alter or replace the historical v0.2 release artifacts or the 18-test PostgreSQL results recorded above. The current verification below was rerun after adding migration 0010.

| Check | Latest result |
|---|---|
| SQLite suite through migration 0010 | 35 passed; one upstream Starlette/AnyIO deprecation warning. Includes regression coverage for redacted validation errors, configured-origin CSRF checks, task-note access/audit, CRM deletion, and task-note exports. |
| PostgreSQL suite and migrations 0005–0010 | Not rerun; local PostgreSQL service was unavailable. Prior 18-test results predate these changes. |
| SQLite upgrade script `python scripts/sqlite_upgrade_smoke.py` | Passed migration 0001–0005 → 0010; legacy approval/business rows preserved; workflow, AI-usage, task extension/notes, contacts/opportunities, projects/SOPs and foreign keys verified. |
| Updated controlled Chromium/SMTP smoke | Passed: redacted field-level validation feedback, test-only `.test` accounts with explicit local opt-in, account/email flows, planning/approval/workflow and approval/plan search, business profile create/edit, task due date/assignment/notes, project/SOP, audited CRM deletes (contact deletion preserves unlinked opportunity; opportunity can be separately deleted), workspace JSON export, session rotation/revocation, governance, invitation acceptance and self-service leave. A 390px mobile navigation/layout check passed with zero uncaught browser page errors. SMTP was local capture only; AI gateway was disabled. |
| Optional model gateway tests | HTTP transport mocked; verified disabled/default and opt-in behavior, endpoint restrictions, objective-only payload, response-schema boundary, secret non-disclosure and daily quota. No provider was contacted. |
| JS/Python static checks, `git diff --check`, and `pip check` | Passed |

Still unverified: PostgreSQL 0005–0010 upgrade and expanded suite, GitHub Actions, Docker/Compose, target staging/deployment, cross-browser/accessibility, concurrency/load, independent security/privacy review, provider policy/real gateway behavior, data retention/deletion operations, and production operations. The gateway adapter is disabled in this environment; no provider was selected or contacted. There is no workflow worker or side-effect executor. v0.9 private beta is NO-GO per `PRIVATE_BETA_RUNBOOK.md`; this remains an unreleased `0.9.0-dev` working tree, not completion or production-readiness evidence.

## Latest local reconciliation evidence — migration 0011 (2026-12-08)

This section supersedes earlier working-tree counts and smoke coverage above for the current local tree only. Historical v0.2 release evidence and the old PostgreSQL 18-test result are unchanged.

| Check | Result |
|---|---|
| `python -m pytest -q` | **45 passed**, one upstream Starlette/AnyIO `BlockingPortal` deprecation warning. |
| `python scripts/sqlite_upgrade_smoke.py` | Passed SQLite upgrade through **0011**; legacy approvals/businesses preserved; milestones, dependencies, project history and foreign keys verified. |
| `python scripts/controlled_account_flow_smoke.py` | Passed in controlled Chromium with local SMTP capture only: redacted validation, registration/verification/reset, planning/approval/workflow/search, task notes/status/filters/dependency add+remove, business milestone/history, project status/history, SOP revision, audited CRM deletion, analytics caveats, governance, workspace export/session controls, invitations, self-leave, 390px mobile layout, and zero uncaught JavaScript errors. |
| `node --check app/static/app.js && node --check app/static/account-action.js` | Passed after the latest UI and smoke-script edits. |
| `python -m compileall -q app tests scripts` | Passed. |
| `git diff --check` | Passed. |
| `pip check` | Passed on the final tree: no broken requirements found. |

A new API regression also verifies verified acceptance for an account that existed before the invitation, and rejection of an expired invitation. Concurrent invitation race conditions remain untested.

The migration conflict remains important: this repository uses `0010_task_comments.sql`; the separate upstream archive has a different `0010_task_notes.sql`. Local migration 0011 is `0011_milestones_dependencies_history.sql`; do not overwrite the repository with the archive. The task note UI retains inline entry. No real model provider was contacted, SMTP mail stayed in a local capture sink, and no agent, workflow worker, or external side effect was executed.

Still unverified: PostgreSQL clean install/upgrades and expanded suite through 0011; actual GitHub Actions; Docker/Compose; staging, trusted proxy/TLS and production SMTP; cross-browser/full accessibility review; load/concurrency; independent security/privacy review; provider choice/terms and real-provider behavior; full account/workspace deletion, retention and deletion propagation; backup/restore/monitoring/incident drills; and authorized beta terms, support ownership, cohort, and go/no-go. Status remains unreleased `0.9.0-dev`; private beta **NO-GO**.

## Current evidence — migration 0012 and race-safe invitations (2026-12-09)

This section describes the current tree only: unreleased `0.9.0-dev`, built from the verified base snapshot `MiFounders-0.9.0-dev-m0011-local-working-snapshot.zip`. That base archive matched its companion `.sha256` (`ee7ff9d96216efa1b73900b26cb5011bc38bb33fe9e330c525fd240ece0fb383`) and contains migrations `0010_task_comments.sql` and `0011_milestones_dependencies_history.sql`. Earlier sections above record older runs (18, 35 and 45 tests) and stay as history.

Run date: 2026-12-09 (UTC). Test environment: SQLite via `MIFOUNDERS_DB_PATH`, `MIFOUNDERS_ENV=test`, `MIFOUNDERS_ALLOW_TEST_EMAILS=true`, a development-only secret.

| Check | Command | Result |
|---|---|---|
| SQLite suite | `python -m pytest -q` | **53 passed, 1 warning** (upstream Starlette/AnyIO `BlockingPortal` deprecation), exit 0, 97.41 s |
| SQLite upgrade smoke | `python scripts/sqlite_upgrade_smoke.py` | PASS: upgrade `0001–0005 → 0012`; legacy approvals/businesses preserved; duplicate pending invitations revoked, index rejects a second pending row, re-invite works after revoke; foreign keys clean; exit 0 |
| Browser smoke | `python scripts/controlled_account_flow_smoke.py` | **BLOCKED**, exit 1: `ModuleNotFoundError: No module named 'playwright'`. Chromium also cannot start here: `ldconfig -p` finds no `libglib-2.0.so`, `libnss3.so` or `libgbm.so`; the session is non-root and `sudo` is refused by the container's no-new-privileges flag. Browser coverage is therefore **not** re-verified for this tree. |
| JavaScript syntax | `node --check app/static/app.js` and `node --check app/static/account-action.js` | Both exit 0 |
| Python compilation | `python -m compileall -q app tests scripts` | exit 0 |
| Patch whitespace | `git diff --check` | exit 0 |
| Dependency health | `python -m pip check` | `No broken requirements found.`, exit 0 |

### What the new tests cover

- Concurrent invitation create from two sessions: exactly one `201`, one `409`, one pending row and one `membership.invitation_created` audit event.
- Concurrent double accept: one `200`, one `409`, one membership row.
- Accept versus revoke on the same invitation: exactly one `200`; the row ends either accepted or revoked, and membership matches the winner.
- Double revoke returns `409` the second time; an expired pending invitation is revoked and replaced, with audit event `membership.invitation_expired_revoked`.
- Viewer read-only matrix: 18 mutations across tasks, task notes, dependencies, businesses, milestones, contacts, opportunities, projects, SOPs, invitations and workspace rename all return `403`, while reads return `200`.
- Workspace rename: owner/admin only, trimmed, unchanged-name no-op, `422` for blank or one-character names, `404` for a foreign tenant, audit event `workspace.renamed`.
- Migration idempotency: repeated `initialize()` adds no duplicate versions; the partial unique index exists; a second pending row for the same organization and email is rejected; a new invitation succeeds after the first is revoked.
- Export scan: another tenant's contact and email are absent, and no password/session/token/secret keys appear in the payload.
- Generic 500: an injected server error returns the fixed JSON message with no exception text or internal marker.

### Migration 0012 engine status

- **SQLite:** executed and verified, including the upgrade path from a pre-0012 database.
- **PostgreSQL:** **not tested.** No PostgreSQL server, listener (ports 5432/55432), `psql` or `pg_isready` exists in this environment, and Docker is unavailable. The migration uses standard PostgreSQL syntax (correlated `UPDATE ... WHERE EXISTS`, `CREATE UNIQUE INDEX ... ON (organization_id, lower(email)) WHERE ...`), but that is reasoning only, not evidence. Run the suite and an upgrade from an existing 0011 database on PostgreSQL before relying on it.

### Limitations of this run

No browser was available, so the skip link, `aria-current`, `aria-busy` loading state, error panel, read-only notice, Escape handling and reduced-motion styles were reviewed by reading the markup and scripts, not by observing them. No PostgreSQL, Docker/Compose, CI, staging, TLS/proxy, real SMTP, load or independent security/accessibility review was available. Status remains unreleased `0.9.0-dev`; private beta **NO-GO**.

## Addendum — 2026-12-09, m0012 follow-up (linked details, edit states, division work lists)

Base: `MiFounders-project-copy-2026-12-09-v0.9.0-dev-m0012.zip`, SHA-256 `00fc281cc11922e638617c86a01ec5849b345228d4c2684b610760cca8b2fb00`, matching its sidecar. The tree was extracted fresh; no m0011 or `0010_task_notes.sql` content was used.

### What changed

- Linked detail dialogs for tasks, contacts, opportunities, projects, procedures, businesses, approvals and saved plans. Each shows stored fields, related records (contact ↔ opportunities, plan → saved tasks, procedure → current text) and role-correct actions.
- Task and project edit modals on the existing PATCH endpoints; a successful edit closes the detail dialog and reloads the workspace. An unchanged project status adds no history row.
- Edit buttons now match server rules: owner/admin for contacts, opportunities, businesses and projects; member and above for tasks. The earlier contact/opportunity edit buttons were shown to members and would have returned 403.
- Onboarding panel has six real steps (four record types, workspace rename, teammate invite) and inserts no sample data.
- People & Teams lists members with assigned and open task counts plus pending invitations. Marketing Studio lists contact records by relationship with an explicit statement that no campaign or channel source exists.
- Detail dialog is labelled with `aria-labelledby`, focuses its heading on open, closes on Escape or backdrop click, and uses a two-column definition list that collapses to one column under 560 px.

### New regression tests (4, total 57)

- `test_child_collections_and_export_are_tenant_scoped`: foreign tenant gets 404 for business milestones, project history, procedure versions, task and procedure lists, export, project/business PATCH and procedure publish.
- `test_project_edit_validation_and_history_is_not_duplicated`: project edit saves name/description/due date; repeated identical status adds one history row; unknown status, blank name, bad date and empty body return 422.
- `test_task_edit_is_member_scoped_and_validated`: member can edit a task; invalid status and one-character title return 422; foreign tenant gets 404.
- `test_migration_0012_revokes_duplicate_pending_rows_before_index`: drops the index, inserts two pending duplicates with different case and timestamps, re-runs the migration file, and asserts the newer row survives and the index is recreated.

### Commands and results

- `python -m pytest -q` — 57 passed, 1 warning (upstream Starlette/AnyIO deprecation), exit 0.
- `python scripts/sqlite_upgrade_smoke.py` — PASS through 0012, exit 0.
- `node --check app/static/app.js`, `node --check app/static/account-action.js` — exit 0.
- `python -m compileall -q app tests scripts` — exit 0.
- `pip check` — no broken requirements.
- `git diff --check` and a trailing-whitespace scan — no new findings.

### Browser checks (manual, real Chromium via the platform browser)

Passed: registration and workspace load; project detail (4 fields, 3 actions); project edit saving `Pilot launch v2`; contact detail with linked opportunity; opportunity detail with linked contact; task detail with focus on the heading and Tab order `× → Edit task`; task edit saving title and status `doing`; project status `active` with history `planned → active`; People & Teams and Marketing Studio panels; 390x844 with no horizontal overflow; sidebar open and Escape close; zero console and page errors.

Not run: `scripts/controlled_account_flow_smoke.py` (`ModuleNotFoundError: No module named 'playwright'`). No screen-reader, contrast, zoom or cross-browser matrix was performed.

### Engine status

Migration 0012 and the new duplicate-cleanup regression ran on SQLite only. PostgreSQL remains untested here: no server, listener, `psql` or `pg_isready`, and no Docker.

### Addendum — task-row layout and smoke locators

- Task rows now use `grid-template-columns: 17px minmax(0,1fr)` with `.task-row-actions { grid-column: 2; flex-wrap: wrap }`, and the 390 px override no longer restores a third column. Measured in Chromium: title width 241 px at 1280x900 and 288 px at 390x844, actions below the title, no horizontal overflow.
- `scripts/controlled_account_flow_smoke.py` now uses `exact=True` for the task and search-result text locators, asserts the created task title text and a minimum width after creation, and checks every visible `.task-title` width at 390 px.
- New regression `test_sop_publish_and_archive_are_owner_scoped_and_audited`: member gets 403 on publish and archive; owner publishes then archives; publishing an archived procedure returns 409; `sop.published` and `sop.archived` audit events exist. Suite total is now 58.