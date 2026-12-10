# MiFounders LiteLLM Metered Gateway

**Status:** CI run #276 passed on code commit `bb92d4453e1a1499cbc81d53a8bf1e3349cc882e`: 93 SQLite tests, 93 PostgreSQL 17 tests, and the application/worker Docker build. The run includes provider expense GL posting, Whop billing, venture attribution, migrations 0021–0022, and cumulative sub-cent AI expense accrual. A documentation-only follow-up commit is undergoing its own CI run. Live provider validation remains outstanding.  
**Scope:** MiFounders only.

## Selected architecture

MiFounders calls a separately operated LiteLLM Proxy over HTTPS. LiteLLM normalizes the three selected provider APIs (OpenAI, Anthropic, Google); the MiFounders application owns the authoritative financial controls.

- MiFounders app/planning_gateway.py validates the enabled catalog alias and current price version.
- Before dispatch, it reserves the estimated maximum cost against every active current-period workspace and global platform budget through app/ai_cost_meter.py, and reserves the same amount from the user's prepaid micro-USD credit balance through app/ai_credit_meter.py. One credit unit equals one micro-USD; a missing or insufficient credit balance blocks dispatch.
- It commits the reservation and atomically claims a one-time dispatch marker before making the network request. A retry cannot redispatch a request after that marker exists, even if the process crashed before it could record the outcome.
- It sends the request to the configured LiteLLM Proxy alias using a scoped proxy key, never a provider key or LiteLLM master key.
- It requires provider-reported prompt and completion token usage, settles the FIN-2 request from the stored MiFounders price version, captures exact prepaid credits at actual micro-USD cost, releases the unused credit reserve, and posts the settled expense to the double-entry GL in USD cents. Exact micro-USD remains in the FIN-2 subsidiary meter; sub-half-cent expenses are not inflated into a minimum cent.
- If the call outcome or usage is uncertain, it marks the request and credit reservation unreconciled and leaves both budget and credits held. It never releases a reservation after dispatch may have reached the provider.
- The user, workspace, model, price version, task class, and token usage are stored in FIN-2 records. The API requires an Idempotency-Key for AI planning; the browser generates and reuses it for a pending request, resets it after success or objective/workspace change, and disables the submit control during dispatch. Planning-preview agent/workflow attribution remains null until the workforce runtime supplies that context; billing orders can now be attributed to a selected workspace venture.

## Initial provider/model selection

The current first-release model catalog uses three quality/cost tiers per provider. Model IDs and published standard API rates were checked against official provider pages on December 10, 2026. Prices below are USD per 1 million input/output tokens; migrations 0018 and 0022 seed dated reference price versions. Verify the account's actual billing tier, regional processing, context length, caching, and any tool charges before enabling a model or creating a replacement price version.

| Provider | Economy | Standard | Premium |
|---|---|---|---|
| OpenAI | gpt-6-luna — $0.05 / $0.25 | gpt-6.2-sol — $2 / $10 | gpt-6.2-astra — $8 / $40 |
| Anthropic | claude-haiku-5-5 — $0.10 / $0.50 | claude-sonnet-5-5 — $2 / $10 | claude-opus-5-5 — $4 / $20 |
| Google Gemini | gemini-4-hydrogen — $1.50 / $7.50 | gemini-4-neon — $3 / $15 | gemini-4-carbon — $4 / $20 |

The LiteLLM aliases are mifounders-openai-economy/standard/premium, mifounders-anthropic-economy/standard/premium, and mifounders-gemini-economy/standard/premium. The exact provider IDs are in litellm.config.example.yaml. Migration 0018 seeds all nine catalog rows as disabled. Migration 0022 corrects GPT-6 Luna to $0.05/$0.25 input/output and $0.005 cached input per million tokens; its prior $0.10/$0.50 reference version is closed. All other seeded standard rates and cached-input prices were checked against provider pricing pages. Models remain disabled. Review the corresponding dated price versions, verify account access and exact model IDs, run quality evaluations, and only then enable the selected models with the operator API.

Official references:
- OpenAI model pricing: https://platform.openai.com/pricing/
- Anthropic model IDs: https://platform.claude.com/docs/en/models/overview
- Anthropic pricing: https://platform.claude.com/docs/en/about-claude/pricing
- Gemini model IDs: https://ai.google.dev/gemini-api/docs/models
- Gemini pricing: https://ai.google.dev/gemini-api/docs/pricing

Do not use Gemini 4 Argon for the initial release: Google documents its deprecation effective December 15, 2026 and automatic routing to Carbon. Use the current Carbon or Neon IDs instead. Google also distinguishes free and paid tiers; production customer data should use the paid tier, whose terms state customer content is not used to improve Google's products.

## Configuration

All variables are optional; AI remains off unless the full set is configured:

- MIFOUNDERS_AI_ENABLED=false — keep false until the deployment has a verified LiteLLM endpoint, provider credentials, enabled model catalog row, current price version, and active workspace/platform budgets.
- MIFOUNDERS_MODEL_BASE_URL=https://<private-litellm-host>/v1 — HTTPS LiteLLM Proxy base URL. No public arbitrary endpoint and no redirects.
- MIFOUNDERS_MODEL_API_KEY — a least-privilege LiteLLM virtual key restricted to approved aliases. Do not use LITELLM_MASTER_KEY.
- MIFOUNDERS_MODEL_NAME — exact LiteLLM alias; it must match model_catalog.model_name.
- MIFOUNDERS_MODEL_ID — MiFounders model_catalog.id.
- MIFOUNDERS_MODEL_PRICE_VERSION_ID — current, operator-configured MiFounders price version.
- MIFOUNDERS_MODEL_TIMEOUT_SECONDS=12
- MIFOUNDERS_AI_DAILY_LIMIT=5 — additional per-user planning request throttle; not a spending budget.

Provider API keys belong only in the LiteLLM Proxy secret store. Keep them out of MiFounders API/worker containers, source control, logs, and chat. Do not pass the LiteLLM master key to the MiFounders application.

The model catalog row must be enabled by an authorized operator, its max_input_tokens must not exceed the price tier being used, and the price version must be effective now. The seed migration deliberately leaves all model rows disabled. Both a matching active workspace budget and global platform budget are mandatory. Missing/expired budgets, disabled models, missing price versions, or an unconfigured proxy fail closed.

## LiteLLM proxy deployment

Use the official container image ghcr.io/berriai/litellm:v1.113.0 as the evaluated baseline. Pin the image tag (or digest after pulling), verify its published cosign signature, and review release notes before upgrades. The proxy should have its own managed PostgreSQL database for virtual keys and configuration; do not couple LiteLLM schema migrations to MiFounders' database. Keep its management API private.

The checked-in litellm.config.example.yaml contains the selected provider model IDs and aliases. Configure provider keys in the proxy's secret manager before deploying, then verify each model ID is enabled for the actual provider account. The nine provider aliases are intentionally separate; do not load-balance across models with different quality characteristics until MiFounders evaluations demonstrate equivalent task quality.

LiteLLM's model cost map is useful for diagnostics, but it is not authoritative for MiFounders financial enforcement. MiFounders' versioned price table and integer micro-USD meter remain the source of truth. Verify that every enabled alias has a corresponding approved MiFounders price version. A missing or zero LiteLLM cost-map price must never be interpreted as a free model.

## Token cap and failure behavior

Migration 0017 adds dispatch_started_at so a process crash between provider dispatch and settlement cannot turn a retry into a duplicate paid call. A reservation with no dispatch marker may be safely claimed; a marked request cannot be dispatched again.

Migration 0020 adds max_input_tokens to the model catalog and enforces the configured price-tier ceiling during reservation. The seeded Claude Haiku 5.5 economy alias is capped at 100,000 input tokens (its base price tier); Gemini 4 aliases are capped at 1,000,000 input tokens (their published context window and flat standard price tier); OpenAI aliases are capped at 1,000,000. New models default to 1,000,000 but operators must set a lower limit where the provider price tier changes sooner. A request whose conservative input-token cap exceeds the model limit is rejected before reservation or dispatch.

Migration 0022 corrects the conservative Gemini 4 cap from 200,000 to 1,000,000 tokens because the current published standard rates are flat through the model's 1M context window. Migration 0019 records cached_input_tokens in the usage settlement. The adapter uses LiteLLM's normalized usage format: prompt_tokens already includes cache-hit and cache-miss tokens, and prompt_tokens_details.cached_tokens reports the cache-hit subset across supported providers. Cached reads settle at the cached-input rate from the exact price version; if no cached-token count is returned, all input is charged at the normal input rate. If the cached rate is zero or unspecified, it falls back to the normal input rate. Provider cache-creation/write tokens (Anthropic cache_creation_input_tokens or OpenAI cache_write_tokens_details) are currently not priced; if returned, the request is marked unreconciled and its reservation stays held rather than risking an undercharge. The reservation still covers the full input cap at the normal rate, so cache discounts reduce actual settlement without weakening the pre-call reserve.

The planning endpoint has a bounded 2,000-character objective and a fixed 900-token output cap. FIN-3 migration 0026 adds request-level prepaid credit reservations and append-only reserve/capture/release/held events; the authenticated balance endpoint is GET /api/ai/credits/balance?workspace_id=.... To avoid under-reserving across different tokenizers, the adapter reserves input capacity using the UTF-8 byte count of the system and user messages plus framing headroom. This is intentionally conservative; it can over-reserve, but cannot be used as an under-reserving estimate. Provider-reported usage settles the reservation after a successful response.

Timeouts, transport errors, HTTP errors, missing usage, malformed usage, and settlement mismatches after dispatch are treated as uncertain outcomes. Their reservation remains held for manual/provider reconciliation. A retry using the same idempotency key is not dispatched again. This can temporarily tie up budget; that is preferable to silently releasing money that may have been charged.

A successful provider response with malformed task JSON is still settled as billable usage before the planning preview is rejected. Prompt caching is only available above each provider/model's minimum prefix length; this short planning endpoint may not reach those thresholds. Stable long agent/system prefixes are the better target for later cache benchmarks. LiteLLM caching reference: https://docs.litellm.ai/docs/completion/prompt_caching.

## Validation and release gates

Automated tests cover:
- Successful LiteLLM-compatible response, request attribution, reservation, and settlement.
- Budget and model-catalog rejection before any network dispatch.
- Timeout and missing-usage cases becoming unreconciled with reservations retained.
- HTTPS endpoint enforcement and duplicate idempotency keys not causing a second dispatch.

Before enabling this in staging:
1. Run SQLite and PostgreSQL 17 suites and the Docker build on the exact branch head.
2. Deploy LiteLLM with verified image signature, separate database, TLS, provider credentials, and least-privilege virtual key.
3. Register each provider alias and verify the actual provider model ID.
4. Seed MiFounders model catalog and price versions from current official provider price sheets; keep models disabled until verified.
5. Configure active platform and workspace budgets.
6. Run one low-cost staging request and verify provider receipt, prompt/completion usage, settlement, and budget balances end to end.
7. Verify timeout/unknown outcomes stay held and have an operator reconciliation procedure.

No provider call or live AI spend is performed by CI tests. No provider credentials are included in the repository.
