# Local and container deployment — v0.2 preview

## SQLite developer mode
Install Python dependencies, then start `uvicorn app.main:app --host 0.0.0.0 --port 8000`. The SQLite file is local development only. `MIFOUNDERS_DB_PATH` overrides its location.

## PostgreSQL / Docker Compose path
The Compose file defines PostgreSQL 18 and the app service. Set two independent secrets in the environment: `POSTGRES_PASSWORD` and `MIFOUNDERS_SECRET_KEY`. Then run `docker compose up --build`. Compose defaults `MIFOUNDERS_COOKIE_SECURE=false` for local `http://localhost` testing. Set it to `true` only when serving through HTTPS in production. The database URL can also be set directly as `MIFOUNDERS_DATABASE_URL=postgresql://user:password@host:5432/database`.

Historical PostgreSQL 17.12 connectivity, migrations through the then-current schema and an 18-test API suite were validated locally as a non-superuser database owner before the v0.4–v0.9 changes. Those results are not evidence for the current working tree: this environment has no PostgreSQL server/listener, and migrations 0005–0012 plus the expanded suite remain unverified on PostgreSQL. Migration 0012 (duplicate cleanup plus a partial unique index on `organization_id, lower(email)`) has only been executed on SQLite; run the suite and an upgrade from an existing 0011 database on PostgreSQL before relying on it. Docker Compose itself is unavailable; the container image, Compose health checks, TLS/proxy behavior, managed database configuration, backups and restore procedures remain untested and must be validated before production.

Use managed secret injection, not committed `.env` values. Use managed PostgreSQL with TLS, least-privilege application role, backups/PITR, restore drills, network restrictions, connection pooling, migration rollback, monitoring, alerting, log redaction, dependency scanning, security review and incident response before any public exposure. Vercel/cloud deployment has not been performed.

## Optional model gateway (disabled by default)

Do not enable this until provider terms, allowed data, privacy notice/consent, retention, cost limits, and security controls are approved. Configuration details and restrictions are in [`AI_MODEL_GATEWAY.md`](AI_MODEL_GATEWAY.md). The adapter reads only server-side environment settings: `MIFOUNDERS_AI_ENABLED`, `MIFOUNDERS_MODEL_BASE_URL`, `MIFOUNDERS_MODEL_NAME`, `MIFOUNDERS_MODEL_API_KEY`, `MIFOUNDERS_MODEL_TIMEOUT_SECONDS`, and `MIFOUNDERS_AI_DAILY_LIMIT`. Inject the API key from a secret manager. Do not place provider secrets in `.env.example`, Compose files, frontend variables, or logs. No provider has been configured or contacted as part of this implementation.