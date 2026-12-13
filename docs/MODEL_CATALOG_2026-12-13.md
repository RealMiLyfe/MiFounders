# MiFounders model catalog seed — 2026-12-13

Migration: `0017_model_catalog_seed.sql`

## Safety state

All 11 model records are inserted with `status='disabled'`. The migration does not enable provider execution, add provider credentials, or change the FIN-2 reservation/settlement path. Enablement requires provider-account verification and a successful end-to-end metered smoke test.

## Catalog

Standard global API list prices, USD per 1 million tokens. The migration stores micro-USD per million tokens (USD × 1,000,000).

| Provider | Exact model ID | Tier | Input USD/MTok | Output USD/MTok | Cached input USD/MTok |
|---|---|---:|---:|---:|---:|
| OpenAI | `gpt-6-luna` | economy | 0.10 | 0.50 | 0.01 |
| OpenAI | `gpt-6.1-terra` | standard | 1.00 | 5.00 | 0.05 |
| OpenAI | `gpt-6.2-sol` | advanced | 2.00 | 10.00 | 0.10 |
| OpenAI | `gpt-6.3-astra` | advanced | 8.00 | 40.00 | 0.40 |
| Anthropic | `claude-haiku-5-5` | economy | 0.10 | 0.50 | 0.01 |
| Anthropic | `claude-sonnet-5-5` | standard | 2.00 | 10.00 | 0.10 |
| Anthropic | `claude-opus-5-5` | advanced | 4.00 | 20.00 | 0.20 |
| Anthropic | `claude-fable-5-2` | advanced | 8.00 | 40.00 | 0.20 |
| Google Vertex AI | `gemini-4-hydrogen` | standard | 1.50 | 7.50 | 0.075 |
| Google Vertex AI | `gemini-4-carbon` | advanced | 4.00 | 20.00 | 0.20 |
| Google Vertex AI | `gemini-4-argon` | advanced | 4.00 | 20.00 | 0.20 |

## Source and pricing qualifications

- OpenAI: https://platform.openai.com/pricing
- Anthropic model IDs: https://platform.claude.com/docs/en/models/overview
- Anthropic prices and cache-hit rates: https://platform.claude.com/docs/en/about-claude/pricing
- Google model lifecycle: https://docs.cloud.google.com/gemini/platform/models/model-versions
- Google Vertex AI Model Garden pricing: https://cloud.google.com/model-garden/pricing

The Google prices above are Google Cloud / Vertex AI global endpoint rates, not a claim about Gemini API (AI Studio) billing. Route those catalog entries through Vertex AI only. The Gemini 4 Carbon and Argon rates reflect the schedule effective December 1, 2026. The Hydrogen rate is the listed global rate.

Claude Haiku 5.5 has a higher input/output rate for prompts over 100,000 tokens ($0.50/$2.50 per MTok); this catalog's base price is only valid at or below that threshold. Keep Haiku disabled until the metering layer can classify long-context pricing, or enforce the threshold before dispatch.

## Metering follow-up required before enabling

The current FIN-2 settlement function calculates standard input and output token cost. Although this catalog stores cached-input prices, FIN-2 does not yet accept provider cached-input token counts, so cached-input rates must not be used for customer billing until that settlement path is extended and tested. Provider-specific long-context, batch, fast/priority, regional, multimodal, tool, and cache-write surcharges are not represented in this base text-token catalog.

No model in this migration is enabled. No API keys are stored in the repository.
