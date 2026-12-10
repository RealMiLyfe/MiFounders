# MiLyfe: MiFounders — v0.9.0-dev (unreleased)

MiFounders is an independent product codebase and does not depend on MiLyfe runtime services. The current working-tree target is a controlled private-beta candidate, not a public release. Preserve released artifacts; PR #2 remains the implementation branch until reviewed and merged.

## Current implementation

- FastAPI same-origin web application with SQLite and PostgreSQL adapters, session/CSRF/origin controls, workspace authorization, and audit-backed business operations.
- Twelve versioned founding-agent specifications and twelve division-specific workflow definitions.
- Authenticated workspace agent registry, persisted approval-gated jobs, workspace-scoped event history, owner/admin review, and worker gateway.
- Separate opt-in worker process with approved-job polling, bounded leases, retries/backoff, expired-lease recovery, and dead-letter marking.
- Central allowlisted tool registry. Current executable tools are deterministic division workflow draft preparation and approved task creation inside the same workspace.
- Idempotent tool execution receipts are committed atomically with task writes; job lifecycle events use a per-job SHA-256 hash chain and have an authenticated verification endpoint.
- Docker Compose staging stack for PostgreSQL 17, API, and worker; staging preflight rejects missing PostgreSQL, weak secrets, insecure cookies, or a non-HTTPS public origin.
- FIN-1/FIN-2 foundation: workspace-scoped double-entry ledger, reversals, hash-chained finance audit events, model price versions, nine disabled OpenAI/Anthropic/Google model catalog entries with dated reference prices, integer micro-USD usage metering, cached-input-aware settlements, per-model input-tier caps, workspace/platform budget reservations, and authenticated finance/usage APIs.
- Metered LiteLLM Proxy adapter for planning previews: reserve-before-dispatch, provider usage and cached-input settlement, workspace/platform budget enforcement, and held reservations for uncertain outcomes. Provider execution remains disabled unless an operator configures an approved model/price, private HTTPS proxy, scoped virtual key, and active budgets.

## Execution limitations

The division workflow draft tool is deterministic and does not call an LLM. Task creation is the only current business-data write available to the worker. No email, external APIs, CRM outreach, public publishing, payments, live billing, filesystem or shell tools, or permission changes are enabled. Whop is the selected payment processor, but its checkout, webhook, subscription, refund, and payout flows remain unimplemented. The worker must be explicitly enabled in its own service.

## Run locally

PowerShell:
    py -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Run the worker separately only after setting up a PostgreSQL database and worker environment:
    MIFOUNDERS_WORKER_ENABLED=true MIFOUNDERS_WORKER_ID=local-worker python -m app.worker

SQLite is for local development and tests; it is not a supported multi-process worker deployment.

## Staging

See docs/DEPLOYMENT.md for the Compose staging stack, required secrets, worker operations, audit verification, retry/recovery, and beta exit gates. Start from staging.env.example; never commit filled secret files.

## Tests

    python -m pytest -q
    docker build -t mifounders:local .

GitHub Actions validates SQLite and PostgreSQL 17 and builds the application/worker image. A green CI run does not mean staging has been deployed or that the independent security and beta gates have passed.
