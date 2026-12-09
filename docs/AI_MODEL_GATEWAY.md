# Optional planning model gateway

**Status:** server-side adapter implemented; disabled by default. No provider has been selected, no credentials are present in this project, and no provider call has been made or validated. This is not a release approval or a finding that any provider's terms are acceptable.

## Operator configuration (all server-side)

Only configure this after reviewing the provider's data processing, retention, training, residency, deletion, and security terms and establishing the required user notice/consent. Inject values through the deployment secret manager; do not put credentials in source control, browser storage, or client-side configuration.

- `MIFOUNDERS_AI_ENABLED=true` — explicit operator enable switch.
- `MIFOUNDERS_MODEL_BASE_URL=https://<approved-host>/v1` — fixed operator-controlled OpenAI-compatible endpoint. HTTPS is required except `http://localhost`/`127.0.0.1` in development. URL credentials/query/fragment are rejected; redirects are not followed; ambient proxy environment variables are not used.
- `MIFOUNDERS_MODEL_NAME=<approved-model-label>`
- `MIFOUNDERS_MODEL_API_KEY=<secret>` — only sent in the server-side Authorization header.
- `MIFOUNDERS_MODEL_TIMEOUT_SECONDS=12` — accepted range 2–45 seconds.
- `MIFOUNDERS_AI_DAILY_LIMIT=5` — per-user/per-workspace UTC-day request cap, accepted range 1–100. Failed provider attempts consume a quota slot.

The endpoint is fixed by server configuration, never by the browser request. The adapter uses a single bounded chat-completions request, no tools/functions, at most 900 output tokens, and validates 1–5 task suggestions against the known division IDs. Invalid response schemas fail closed. The provider's output remains untrusted and is only previewed.

## User flow and data boundary

1. The default path is local rule-based planning and makes no network call.
2. If the operator enables a complete gateway configuration, an owner/admin can explicitly check the per-preview AI opt-in. The UI discloses that only the objective text is sent to the configured provider; no user identity, workspace records, capability catalog, secrets, or tools are supplied.
3. `data_consent=true` is required by the API for every model call. The provider can retain/process input according to its own terms; the checkbox does not replace an adequate privacy notice or policy decision.
4. A 15-minute preview is stored for review. Committing saves user-approved task records; it does not execute tools or external actions. Discard/expiry prevents commit. After commit, the transient preview prompt/draft is scrubbed, while saved task descriptions remain workspace records.
5. `ai_planning_usage` stores only user/workspace/day/count and update time, not prompts, model outputs, or credentials. Audit events record model label, objective character count, and outcome, not objective content or API key.

## Failure and verification behavior

- Missing/invalid config returns a disabled state; the ordinary rule-based preview continues to work.
- Provider transport/status/JSON/schema errors return a generic safe error; no raw response or secret is returned to the browser. No automatic provider retry/failover is performed.
- Automated tests mock the HTTP client. They validate TLS/config checks, disabled-by-default behavior, opt-in, objective-only payload, output schema boundaries, quota enforcement, and secret non-disclosure. They do **not** validate real provider behavior, provider policy, deliverability, cost billing, model safety/refusal, privacy terms, or availability.
- Before enabling with real data, complete provider review, privacy notice/consent, retention and deletion plan, data-class policy, redaction decisions, budget monitoring, production network controls, and an independent security review. Keep model calls disabled until those gates pass.