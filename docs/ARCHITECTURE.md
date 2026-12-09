# Architecture decisions — MiFounders v0.2.0

## Product boundary
MiFounders is an independent product and repository. Branding is not a runtime dependency. No historical Dropbox archives were imported. The official logo is stored at `app/static/official-logo.webp`.

## Technology choices
- **FastAPI 0.115.12**, Python 3.11+: pinned typed HTTP/API foundation, OpenAPI. MIT; active upstream. See `docs/OPEN_SOURCE_RESEARCH.md`.
- **Vanilla HTML/CSS/JavaScript** served same-origin. Small install surface, no external browser assets or Node build requirement in the initial product shell.
- **SQLite** for local low-friction development. **PostgreSQL** is the intended shared/production datastore. `app/db.py` provides a small psycopg adapter to reuse parameterized query logic. PostgreSQL 18 is the optional Compose service. Connection pooling, live integration tests, failover, PITR, and load tests are not yet implemented.
- **Psycopg 3.3.9** pinned for PostgreSQL support. Current version/release and LGPL-3.0-only licensing were reviewed; obligations are documented in the research snapshot.
- **Authentication:** cryptographically random opaque session IDs; only HMAC-SHA256 fingerprints are persisted. Browser uses HttpOnly SameSite=Lax cookie, a session-bound HMAC CSRF challenge returned from `/api/auth/me`, custom request header, exact origin check when present, and Fetch Metadata defense. Bearer auth remains an API compatibility path, but no bearer token is issued by browser login.
- **Workflows / AI execution are deferred.** Pydantic AI and Temporal remain candidates, not runtime dependencies. Agent specs are never a permission boundary.

## Data and migrations
SQL files in `migrations/` run in lexical version order and are recorded in `schema_migrations`. The current DDL uses portable simple types and constraints. SQLite and PostgreSQL have not yet been run through the same full integration suite. Treat the Postgres adapter as preview until CI tests against a real Postgres service pass.

## Tenant model
Organizations own workspaces; a user is attached by an organization membership. Workspace queries must resolve membership server-side before returning business/task/agent/approval data. Application-level checks are present; PostgreSQL Row Level Security is not enabled. Cross-organization isolation is tested using SQLite. Higher-scale tenant enforcement, ownership changes, team invitation workflows and granular division-level permissions remain open.

## Security boundaries
The app enforces authorization independently of model or agent instructions. Browser-side state stores only CSRF material, not the session cookie. High-impact approvals are persisted review records only; approvals do not invoke any tool. Production requires a managed secrets store, HTTPS, secure cookies, DB policy review, migration validation, and operational controls.