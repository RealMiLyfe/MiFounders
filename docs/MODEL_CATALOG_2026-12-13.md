# MiFounders model catalog refresh — 2026-12-13

Migration: `0029_current_provider_catalog_refresh.sql`

## Catalog structure and safety

MiFounders retains its existing nine stable internal LiteLLM aliases (economy, standard, premium for each of the three providers). This migration updates the concrete `provider_model_name` behind each alias and appends immutable provider price versions. It does not add duplicate catalog rows.

All nine aliases remain `disabled`, and prices remain unapproved. No API keys are stored in the repository. Provider execution stays disabled until credentials, account access, provider-specific usage capture, and end-to-end FIN-2 reserve/settle tests are verified.

## Current provider mapping

Standard global text-token list prices, USD per 1 million tokens. Database rates are integer micro-USD per million tokens.

| Internal alias | Provider | Exact provider model ID | Input USD/MTok | Output USD/MTok | Cached input USD/MTok |
|---|---|---|---:|---:|---:|
| OpenAI economy | OpenAI | `gpt-6-luna` | 0.10 | 0.50 | 0.01 |
| OpenAI standard | OpenAI | `gpt-6.1-terra` | 1.00 | 5.00 | 0.05 |
| OpenAI premium | OpenAI | `gpt-6.3-astra` | 8.00 | 40.00 | 0.40 |
| Anthropic economy | Anthropic | `claude-haiku-5-5` | 0.10 | 0.50 | 0.01 |
| Anthropic standard | Anthropic | `claude-sonnet-5-5` | 2.00 | 10.00 | 0.10 |
| Anthropic premium | Anthropic | `claude-opus-5-5` | 4.00 | 20.00 | 0.20 |
| Google economy | Google Vertex AI | `gemini-4-hydrogen` | 1.50 | 7.50 | 0.075 |
| Google standard | Google Vertex AI | `gemini-4-carbon` | 4.00 | 20.00 | 0.20 |
| Google premium | Google Vertex AI | `gemini-4-argon` | 4.00 | 20.00 | 0.20 |

## Official sources

- OpenAI model pricing: https://platform.openai.com/pricing/
- Anthropic model IDs: https://platform.claude.com/docs/en/models/overview
- Anthropic prices and prompt-cache rates: https://platform.claude.com/docs/en/about-claude/pricing
- Google model lifecycle: https://docs.cloud.google.com/gemini/platform/models/model-versions
- Google Vertex AI Model Garden pricing: https://cloud.google.com/model-garden/pricing

Google pricing in this catalog is specifically the Google Cloud / Vertex AI global endpoint rate card. It is not a claim about Gemini API (AI Studio) pricing; the Google aliases must route through Vertex AI. Carbon and Argon reflect the rate schedule effective December 1, 2026.

Claude Haiku 5.5's $0.10/$0.50 base tier applies to prompts up to 100,000 input tokens. Above 100,000 tokens, the published rate is $0.50/$2.50 per MTok. The catalog caps the economy alias at 100,000 input tokens until a separate long-context price tier is implemented.

## Billing and dispatch safeguards

- Existing MiFounders budget reservations, usage settlements, and financial ledger remain authoritative.
- Price changes are new immutable rows in `model_price_versions`; historical price rows are retained.
- Cached-input prices are recorded, and the existing cached-token settlement migration stores cache-read counts. The provider adapter must pass actual cached-input token counts into settlement before cached usage is billed at the discounted rate.
- Long-context, batch, fast/priority, regional, multimodal, tool, and cache-write surcharges are not represented by these base text-token prices.
- Open-weight models remain a roadmap item and are not enabled in this catalog refresh.
