# Staging security preflight hardening

**Scope:** MiFounders only. This preflight is a configuration gate, not a security certification or deployment.

## Checks performed before the API or worker starts

- A complete PostgreSQL DSN is required. SQLite, missing credentials/database, localhost and placeholder database hosts are rejected.
- The app secret must be at least 48 non-whitespace characters, have meaningful character diversity, and not be a known placeholder.
- The public base URL must be a real HTTPS origin without path, query, fragment or placeholder host.
- Secure cookies and an explicit staging/production environment are required.
- Whop credentials must be supplied as a complete set and staging only permits the sandbox environment.
- Worker startup requires the explicit worker-enabled switch and a bounded safe worker identifier.
- If model inference is explicitly enabled, startup also requires a fixed HTTPS LiteLLM URL without embedded credentials, a scoped virtual key (not the master key), recorded provider/privacy review, an approved data-processing notice, and configured workspace/platform budgets.

## AI remains opt-in

The example environment keeps `MIFOUNDERS_AI_ENABLED=false`. The additional approval variables are deployment attestations, not substitutes for a real review or user consent. Do not set them to true until the named approvals, notices, budget records and provider account review are actually complete.

Required attestations when enabling AI:

- `MIFOUNDERS_AI_PROVIDER_REVIEW_APPROVED=true`
- `MIFOUNDERS_AI_DATA_NOTICE_APPROVED=true`
- `MIFOUNDERS_AI_BUDGETS_CONFIGURED=true`

The provider key must be a least-privilege LiteLLM virtual key. Never inject the LiteLLM master key into the MiFounders app.

## Verification

`pytest -q tests/test_staging_preflight.py` covers valid staging/worker configuration, malformed and local database DSNs, low-entropy/placeholder secrets, placeholder or non-HTTPS origins, unsafe worker IDs, incomplete AI approval gates, master-key rejection and Whop production credential rejection.

The preflight does not verify that the database is reachable, that DNS/TLS certificates are valid, that secrets are actually stored in a secret manager, that a provider account is billed correctly, or that a privacy/legal review is substantively adequate. Those remain deployment and human-review gates.
