# Foundation research snapshot — refreshed 2026-12-08

| Candidate | Decision | License/source and fit |
|---|---|---|
| FastAPI | Adopted, pinned 0.115.12 | MIT; active upstream releases. Typed API/OpenAPI with low local setup burden. https://github.com/fastapi/fastapi |
| Python | Adopted, 3.11+ | Low resource deployment and mature API/data ecosystem. |
| SQLite | Adopted for local development only | Public domain; zero-service local setup. Not the shared production database. https://sqlite.org/copyright.html |
| PostgreSQL | Production datastore target; adapter preview | PostgreSQL License; current upstream docs/release records list PostgreSQL 19 (Nov 2026). Compose pins supported PostgreSQL 18 image for a stable major line. https://www.postgresql.org/docs/current/ |
| Psycopg | Adopted for PostgreSQL adapter, pinned `psycopg[binary]==3.3.9` | Active PostgreSQL Python driver; PyPI reported v3.3.9 (Nov 12, 2026) and LGPL-3.0-only. Review LGPL obligations for redistribution and pinning. https://pypi.org/project/psycopg/ and https://www.psycopg.org/psycopg3/docs/ |
| Next.js | Deferred | MIT and actively maintained, but vanilla same-origin UI is enough at this stage; avoid a separate Node stack until needed. https://nextjs.org/docs |
| Pydantic AI | Evaluate for v0.4/v0.5 | MIT, active model-neutral typed agent framework; not integrated yet. https://github.com/pydantic/pydantic-ai |
| Temporal | Evaluate for v0.6 | MIT durable workflow engine; self-hosting carries operational overhead. Not integrated. https://github.com/temporalio/temporal |
| OpenTelemetry | Candidate for v0.8 | Open standard; no exporter/vendor selected. https://opentelemetry.io/docs/languages/python/ |
| Redis | Deferred | No cache/queue need justified in this bootstrap. |
| LiteLLM | Deferred | Model-gateway option; do license/security/maintenance review before adoption. |
| S3-compatible object storage | Deferred | No file-upload capability yet. |

All Python dependencies are pinned in `requirements.txt`. Psycopg and the Postgres adapter were installed/import-tested locally, but no database service was available; live integration remains unverified. Framework candidate research is not a security audit. Review upstream release notes, advisories, and license before production upgrades.