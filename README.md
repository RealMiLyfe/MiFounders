# MiLyfe: MiFounders — v0.9.0-dev (unreleased)

MiFounders is an independent product codebase and does not depend on MiLyfe runtime services. The current working-tree target is v0.9 private-beta readiness, not an official release. The released v0.2.0 artifacts remain unchanged. The original `app/static/official-logo.webp` binary asset is not included in this GitHub import yet. The Dropbox ZIP text-extraction path exposed source text but not binary bytes; restore that asset from the original archive before treating the UI asset set as complete.

## Released v0.2.0 foundation

- FastAPI API and responsive same-origin web application with SQLite and PostgreSQL adapters.
- Opaque `HttpOnly`, `SameSite=Lax` sessions, session-bound CSRF, same-origin/Fetch Metadata defenses, login throttling, and server-side workspace checks.
- Business/task/approval/audit records and a deterministic planning scaffold. The released archive is historical; its PostgreSQL evidence does not cover the later migrations.

## Current v0.9.0-dev working tree (unreleased; partial)

- Email verification, password reset, invitations, audited governance role specifications, independent review, workflow plan records, cancellation, and payload-bound approvals.
- Migrations 0008–0012 add business descriptions/objectives, tenant-scoped contacts/opportunities, tasks, projects/SOPs, task comments, business milestones, task dependencies, project status history, and one-pending-invitation-per-email uniqueness. Task status/assignee/priority/due-date filters and operations/sales/governance/export/session flows have API/UI paths. Contacts and opportunities have inline edit modals; governance has audited workspace rename/create; the shell has a skip link, loading/error/read-only states, `aria-current` navigation and reduced-motion styles. Task rows place every action control below the title, so a long title keeps a readable width on desktop and at 390 px. Linked detail views now open for tasks, contacts, opportunities, projects, procedures, businesses, approvals and saved plans, with task and project edit modals, contact-to-opportunity links, a six-step onboarding panel, and People & Teams and Marketing Studio panels built only from stored records.
- The optional server-side model adapter remains disabled by default and requires operator configuration plus per-request consent. No provider is configured or contacted; no external actions execute.
- Validation here is local only: tests and browser smoke do not equal a released v0.9 or a completed private beta. See the roadmap and validation ledger for remaining gates.

## Local run (Windows 11 / macOS / Linux)

Python 3.11+:

```powershell
py -m venv .venv
.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`, register your own account, and use the local SQLite database. Local HTTP uses a non-Secure cookie for development. To test production cookie attributes locally, configure HTTPS and `MIFOUNDERS_COOKIE_SECURE=true`.

## PostgreSQL path

Set `MIFOUNDERS_DATABASE_URL=postgresql://user:password@host:5432/database` and `MIFOUNDERS_SECRET_KEY` to a randomly generated secret. For local Docker Compose, provide `POSTGRES_PASSWORD` and `MIFOUNDERS_SECRET_KEY`, then run `docker compose up --build`. Compose configures a PostgreSQL service and defaults `MIFOUNDERS_COOKIE_SECURE=false` for local `http://localhost` testing. Set it to `true` only when serving through HTTPS. Docker Compose itself was not available in this build environment, so its health checks, image build, proxy/TLS path and deployment behavior remain untested.

For a Windows PowerShell secret, generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep secrets out of source control. API documentation is generated at `/docs`.

## Tests

```bash
python -m pytest -q
```

Current local validation (2026-12-09 run of this tree): `python -m pytest -q` — 58 passed, one upstream Starlette/AnyIO deprecation warning; SQLite upgrade smoke through migration **0012** passed; `node --check` for both app scripts, Python compileall, `git diff --check`, and `pip check` passed. The suite now covers concurrent invitation create/accept/revoke races, double revoke, expired-invitation reissue, the viewer read-only matrix, audited workspace rename, migration idempotency plus the pending-invitation unique index, export secret/tenant scanning, and the generic 500 response. The scripted `scripts/controlled_account_flow_smoke.py` was **not** rerun: the `playwright` Python module is absent here. Manual checks in a real Chromium browser covered the new detail views, task and project edit, project status history, 390 px layout, Escape-to-close and zero console errors. Historical PostgreSQL results (18 tests) predate v0.4–v0.9; migrations 0005–**0012** and the expanded suite remain unverified on PostgreSQL. These checks do not replace broader browser/accessibility coverage, Compose/deployment validation, or independent security review.

## Layout

- `app/main.py` — API, session auth, CSRF controls, throttling, permission checks, and audit-backed mutations.
- `app/db.py` — SQLite/PostgreSQL connection adapters and migration runner.
- `app/agents/founding_agents.json` — 12 versioned founding role specifications.
- `app/static/` — responsive UI and official logo.
- `migrations/` — ordered, tracked SQL migrations.
- `docs/` — architecture, security limitations, AI gateway configuration, deployment, roadmap, and workflow technology decision requirements.
- `tests/` — API and isolation tests.
- `releases/` — release notes; generated ZIP/bundle artifacts are excluded from Git.

## Not implemented

MFA/SSO, session refresh, configured/validated model provider (gateway adapter exists but is disabled by default), agent/tool execution, multi-agent delegation, finance accounting, full CRM lifecycle/merge/bulk operations, integrations, workflow dispatch/workers, retries/backoff, timeout enforcement, dead-letter recovery, observability, production backups/restore, penetration test, or cloud release. Email verification and password reset endpoints/UI are present but remain preview-grade; outbound SMTP delivery, link expiry in production, browser usability and operational recovery are not externally validated. Planning-linked approval records are payload-bound and expire, but still authorize no external action. Review `docs/SECURITY.md` and `docs/ROADMAP.md` before exposure to real user data.