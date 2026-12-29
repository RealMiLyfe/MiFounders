# Staging security preflight

**Scope:** MiFounders only. This is a fail-closed configuration check, not a security certification, deployment, or authorization to open beta.

## Checks performed before the API or worker starts

- A complete PostgreSQL DSN is required: PostgreSQL scheme, host, database name, username and password. Local and placeholder hosts are rejected. Only the documented connection query parameters `sslmode`, `application_name` and `connect_timeout` are accepted.
- The application secret must be at least 48 characters, contain meaningful character diversity, and contain no whitespace or known placeholder prefix.
- The public base URL must be a real HTTPS origin without path, query, fragment or placeholder host.
- Secure cookies and an explicit `staging` or `production` environment are required.
- Staging remains invite-only, requires verified email, and requires transactional email configuration with STARTTLS.
- Whop credentials must be supplied as a complete set; staging only permits the sandbox environment.
- Worker startup requires the explicit worker-enabled switch and a bounded safe worker identifier.
- When model inference is enabled, startup requires a fixed HTTPS LiteLLM endpoint without embedded credentials, a scoped virtual key (never the master key), recorded provider/privacy review, an approved user data-processing notice, configured workspace/platform budgets, and—on staging—the separate explicit AI staging approval.

## AI remains disabled by default

The example configuration keeps `MIFOUNDERS_AI_ENABLED=false`. The preflight does not enable a provider, make a model call, or prove that a provider's prices or privacy terms are correct. Approval variables are deployment attestations and must only be set after the underlying review and evidence actually exist.

Required attestations when model inference is enabled:

- `MIFOUNDERS_AI_PROVIDER_REVIEW_APPROVED=true`
- `MIFOUNDERS_AI_DATA_NOTICE_APPROVED=true`
- `MIFOUNDERS_AI_BUDGETS_CONFIGURED=true`
- `MIFOUNDERS_AI_STAGING_APPROVED=true` (staging only)

The last setting does not replace provider privacy review, exact model-price verification, usage attribution, spend limits or user notice. Arena AI remains separately disabled until its privacy terms and accurate model-level cost attribution are resolved.

## Verification

Run:

```bash
python -m pytest -q tests/test_staging_preflight.py
```

The regression tests cover complete/incomplete/local/placeholder database DSNs, weak and placeholder secrets, HTTPS origin validation, unsafe worker identifiers, staging admission and email gates, Whop sandbox-only configuration, and model gateway/key/privacy/budget approval requirements.

## Limits

The preflight does not prove that the database is reachable, DNS/TLS certificates are valid, secrets are stored in a secret manager, a provider account is billed correctly, model-level usage is accurately attributed, backups are recoverable, or a privacy/legal review is substantively adequate. Those remain separate deployment, operational and human-review gates.
