# MiFounders

**MiFounders** is an independent founder and business operating platform. It brings core business operations, a controlled AI workforce foundation, and governance into one workspace. MiLyfe is a brand reference only; MiFounders has its own application, data, identity, and deployment boundary.

> **Current status:** integrated development build. The application code is integrated into `main` and the integration candidate passed the full automated CI matrix. This is not a deployed staging service, public beta, or production release.

## Product areas in the current build

- **Founder HQ:** workspace overview and operating records.
- **People & Teams:** workspace membership and team/task visibility.
- **Business Builder:** structured operating blueprints.
- **Venture Studio:** opportunity validation, experiments, evidence and stage gates.
- **Sales & Growth:** pipeline, ownership, follow-ups and activity history.
- **Marketing Studio:** campaign lifecycle records and related workflows.
- **Intelligence & Analytics:** operational visibility with clear limits on what the metrics represent.
- **AI Workforce:** versioned founding-agent specifications, capability grants, workspace-scoped jobs, independent approvals and audit history.
- **Automation Engine:** versioned workflow definitions, schedules, event/outbox foundations, approvals and recovery controls.
- **Legal & Governance:** workspace governance, holds and retention visibility.
- **Finance:** double-entry ledger, AI cost/credit controls, monetization revenue events and operator-driven reconciliation.
- **Billing foundation:** Whop sandbox adapter, webhook verification, entitlements, refund/dispute controls and payout records.

The current AI workforce is deliberately bounded. Internal deterministic tools can draft division workflows and create same-workspace tasks under the configured permission and approval rules. It is not an unrestricted autonomous agent.

## Technology

- FastAPI / Python application and same-origin HTML, CSS and JavaScript interface.
- SQLite for local development and tests.
- PostgreSQL 17 for integration and the intended multi-process deployment datastore.
- Separate API and worker containers in the Compose staging definition.
- Versioned SQL migrations, workspace authorization, audit records, and browser regression tests.
- LiteLLM-compatible metered gateway and model catalog. Paid model execution is disabled unless the required private endpoint, model approval, budgets, and prepaid credit controls are configured.

## Validation evidence

The reconciled integration candidate passed GitHub Actions:

- SQLite test suite.
- Controlled Chromium browser journey with local SMTP capture.
- PostgreSQL 17 integration suite.
- Staging Compose configuration contract.
- Application and worker Docker image build.
- Fail-closed staging preflight tests.
- Pinned dependency audit.

The exact integrated feature tree was validated before merge. The merge itself changes repository history; the integration CI evidence is the evidence for the feature tree, not a claim that a staging service has been deployed.

## Important release boundaries

The following are **not** implied by the successful CI run:

- A live staging or production deployment.
- Live customer data, a private beta cohort, or public launch.
- Paid AI provider calls or Arena AI activation.
- Live Whop checkout, payouts, refunds, or other real money movement.
- External email campaigns, social publishing, CRM outreach, or third-party automation.
- Complete account/workspace deletion and retention propagation.
- Independent security, privacy, accessibility, accounting, or legal sign-off.
- Backup/restore and disaster-recovery drills or production load validation.

Keep external side effects and provider execution disabled until the exact environment, credentials, policies, and release gates have been separately approved and tested.

## Run locally

Use Python 3.11+.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

For local development, SQLite is suitable for a single API process. Do not use SQLite for a multi-process API/worker deployment.

## Run tests

```powershell
python -m pytest -q
```

For the full PostgreSQL, browser, Compose and container validation, use the repository's GitHub Actions workflows. Review the workflow output for the exact commit being considered.

## Staging architecture

The checked-in `compose.yaml` defines PostgreSQL 17, the API, and a separate worker. See:

- `docs/DEPLOYMENT.md`
- `docs/AI_WORKFORCE_RUNTIME_V1.md`
- `docs/FIN1_FIN2_IMPLEMENTATION_AND_WHOP.md`
- `docs/PRIVATE_BETA_RUNBOOK.md`

A hosting target and operational owner have not been approved. Do not deploy until the founder has approved the MiFounders-only environment, database, secrets, TLS, backups, access controls, support ownership and rollback plan.

## Project boundary

All code and operations in this repository belong to MiFounders. Do not add MiLyfe runtime dependencies or unrelated projects here.
