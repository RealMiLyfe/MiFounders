# MiFounders model catalog — corrected 2026-12-13

Migrations: `0033_current_provider_catalog_refresh.sql` and `0034_correct_openai_standard_model_and_price.sql`.

## Catalog structure and safety

MiFounders retains nine stable internal LiteLLM aliases: economy, standard, and premium for OpenAI, Anthropic, and Google Vertex AI. The database stores the candidate provider model ID and effective-dated, immutable reference-price versions. These rows are disabled and unapproved. Migration 0034 corrects the OpenAI standard alias from GPT-6.1 Terra to GPT-6.2 Sol without rewriting historical price records.

All nine aliases remain **disabled** and prices remain unapproved. No API keys are stored in the repository. Provider execution remains disabled until provider account access, credentials, usage normalization, and end-to-end FIN-2 reserve/settle tests are verified.

## Current provider mapping

Standard global text-token list prices in USD per 1 million tokens. Database rates are integer micro-USD per million tokens.

| Internal alias | Provider | Exact provider model ID | Input | Output | Cached input |
|---|---|---|---:|---:|---:|
| OpenAI economy | OpenAI | `gpt-6-luna` | $0.10 | $0.50 | $0.01 |
| OpenAI standard | OpenAI | `gpt-6.2-sol` | $2.00 | $10.00 | $0.10 |
| OpenAI premium | OpenAI | `gpt-6.3-astra` | $8.00 | $40.00 | $0.40 |
| Anthropic economy | Anthropic | `claude-haiku-5-5` | $0.10 | $0.50 | $0.01 |
| Anthropic standard | Anthropic | `claude-sonnet-5-5` | $2.00 | $10.00 | $0.10 |
| Anthropic premium | Anthropic | `claude-opus-5-5` | $4.00 | $20.00 | $0.20 |
| Google economy | Google Vertex AI | `gemini-4-hydrogen` | $1.50 | $7.50 | $0.075 |
| Google standard | Google Vertex AI | `gemini-4-carbon` | $4.00 | $20.00 | $0.20 |
| Google premium | Google Vertex AI | `gemini-4-argon` | $4.00 | $20.00 | $0.20 |

Prices above are reference standard global text-token rates, not a guarantee of account-specific billing. The OpenAI Standard correction is based on the official model and pricing pages. Anthropic and Vertex price bases reference official rate cards, but the exact model IDs, availability, and account eligibility still require re-verification before activation. Google aliases must route through Vertex AI, not the separate Gemini Developer API. No model is enabled.

## Corrective OpenAI standard price version

Migration 0034:
- Sets `model-openai-standard.provider_model_name` to `gpt-6.2-sol`.
- Closes the superseded GPT-6.1 Terra price version at 2026-12-13 19:45 UTC.
- Appends `price-openai-standard-20261213-v5` at $2/$10 per million input/output tokens and $0.10 cached input.
- Retains prior price rows for historical usage reconstruction.

GPT-6.2 Sol's official pricing page lists $2.00 input, $10.00 output, and $0.10 cached input per million tokens. The model supports substantially larger contexts, but MiFounders deliberately retains a 200,000-token input cap until long-context tier pricing is separately represented.

## Provider routing

The checked-in `litellm.config.example.yaml` maps all nine stable MiFounders aliases to these exact upstream IDs. OpenAI and Anthropic use their native API credentials held only by LiteLLM. Google routes use the `vertex_ai/` LiteLLM provider with Vertex project, location, and credentials; this is required to match the Vertex AI price basis.

## Financial and dispatch safeguards

- MiFounders' FIN-2 budget reservation, actual-usage settlement, cost attribution, prepaid-credit reservation/capture, and double-entry ledger remain authoritative.
- LiteLLM's own spend/cost data is diagnostic only; it cannot authorize or settle MiFounders charges.
- Price changes append a new `model_price_versions` row; historical versions are retained.
- The planning adapter reserves workspace and global platform budgets plus prepaid credits before dispatch.
- It requires provider-reported prompt and completion token counts. Cached-input usage is charged at the stored cached-input rate only when normalized usage reports the cache-hit count.
- Cache-write, long-context, batch/fast, regional, multimodal, grounding, and tool surcharges are not yet priced. Such responses must remain unreconciled rather than be undercharged.
- Unknown provider outcomes retain reservations for reconciliation; they are not silently released.
- Open-weight models remain a roadmap item and are not enabled in this catalog.

## Official references

- OpenAI model: https://developers.openai.com/api/docs/models/gpt-6.2-sol
- OpenAI prices: https://developers.openai.com/api/docs/pricing
- Anthropic models: https://platform.claude.com/docs/en/models/overview
- Anthropic prices: https://platform.claude.com/docs/en/about-claude/pricing
- Google Vertex AI prices: https://cloud.google.com/model-garden/pricing
- LiteLLM Vertex AI configuration: https://docs.litellm.ai/docs/providers/vertex
