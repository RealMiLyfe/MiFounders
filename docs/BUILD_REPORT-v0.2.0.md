# Build report — MiFounders v0.2.0 foundation preview

**Date:** 2026-12-08  
**Git source:** local branch `main`; release commit recorded in the Git bundle.  
**Milestone status:** core slice delivered; v0.2 remains in progress. This is not a private-beta or production release.

## Implemented
- Browser sign-in changed from JavaScript-readable sessionStorage bearer token to an opaque HttpOnly SameSite cookie.
- Session identifiers are random; only keyed HMAC-SHA256 session fingerprints are persisted. Server-side revocation and 12-hour expiry.
- Session-bound HMAC CSRF tokens, `X-CSRF-Token` checks, exact Origin/Referer checks when supplied, and cross-site Fetch Metadata rejection for cookie-authenticated state changes.
- Failed-login throttle/lockout with HMAC-derived email/IP fingerprint (no raw IP/email stored in throttle table): eight failures in 15 minutes, then a 15-minute lockout.
- Ordered SQL migrations tracked in `schema_migrations`; added the authentication-throttle migration.
- SQLite development adapter and optional PostgreSQL adapter using pinned psycopg 3.3.9; Compose provides a PostgreSQL 18 service.
- Updated UI to use same-origin cookies/CSRF header; session state no longer saved to sessionStorage.
- Updated architecture, deployment, API, research, security, roadmap, release notes, and implementation ledger.

## Verification
- `python -m pip install -r requirements.txt`: passed, including Psycopg 3.3.9 binary package installation.
- `python -m pytest -q`: **12 passed**, one upstream Starlette/AnyIO deprecation warning.
- `python -m compileall -q app tests`: passed.
- `node --check app/static/app.js`: passed.
- Migration runner created and recorded `0001_initial` and `0002_auth_rate_limits` in SQLite.
- Tests cover password hashing, secure-cookie attributes under HTTPS test client, CSRF and Origin rejection, session revocation, throttling, migration tracking, task/approval/agent workflows and cross-organization isolation.
- Source archive and Git bundle SHA-256 checks and structural integrity checks are run during release packaging.

## Explicitly not verified
- No live PostgreSQL instance or Docker executable was available. Psycopg was installed/import-tested, but actual PostgreSQL DDL execution, migrations, concurrency, queries, and Compose health/dependency behavior are unverified.
- No production proxy/TLS configuration, browser automation, email verification, account recovery, MFA/SSO, member invitations, pooled connections, backup/restore drill, monitoring, load test, or independent security review.
- No model, agent, integration, financial transaction, or external workflow execution was added.