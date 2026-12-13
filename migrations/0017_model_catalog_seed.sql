-- MiFounders model catalog v1 (2026-12-13).
-- Catalog entries are deliberately DISABLED until provider credentials, exact account
-- availability, live model IDs, and an end-to-end metered smoke test are verified.
-- Rates are standard global API prices in USD per 1M tokens, stored as micro-USD.
-- Cached-input rates are recorded for catalog accuracy; current FIN-2 settlement must
-- be extended to account for cached_input_tokens before any cached-usage billing is enabled.

INSERT INTO model_catalog(id,provider,model_name,model_tier,status,data_policy,created_at) VALUES
('mdl_openai_gpt_6_luna','openai','gpt-6-luna','economy','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_openai_gpt_6_1_terra','openai','gpt-6.1-terra','standard','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_openai_gpt_6_2_sol','openai','gpt-6.2-sol','advanced','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_openai_gpt_6_3_astra','openai','gpt-6.3-astra','advanced','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_anthropic_claude_haiku_5_5','anthropic','claude-haiku-5-5','economy','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_anthropic_claude_sonnet_5_5','anthropic','claude-sonnet-5-5','standard','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_anthropic_claude_opus_5_5','anthropic','claude-opus-5-5','advanced','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_anthropic_claude_fable_5_2','anthropic','claude-fable-5-2','advanced','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_google_gemini_4_hydrogen','google','gemini-4-hydrogen','standard','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_google_gemini_4_carbon','google','gemini-4-carbon','advanced','disabled','standard','2026-12-13T00:00:00+00:00'),
('mdl_google_gemini_4_argon','google','gemini-4-argon','advanced','disabled','standard','2026-12-13T00:00:00+00:00')
ON CONFLICT(provider,model_name) DO NOTHING;

INSERT INTO model_price_versions(
 id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,
 cached_input_micro_usd_per_million,effective_from,effective_to,source_url,created_at
) VALUES
('price_openai_gpt_6_luna_20261213','mdl_openai_gpt_6_luna','USD',100000,500000,10000,'2026-12-13T00:00:00+00:00',NULL,'https://platform.openai.com/pricing','2026-12-13T00:00:00+00:00'),
('price_openai_gpt_6_1_terra_20261213','mdl_openai_gpt_6_1_terra','USD',1000000,5000000,50000,'2026-12-13T00:00:00+00:00',NULL,'https://platform.openai.com/pricing','2026-12-13T00:00:00+00:00'),
('price_openai_gpt_6_2_sol_20261213','mdl_openai_gpt_6_2_sol','USD',2000000,10000000,100000,'2026-12-13T00:00:00+00:00',NULL,'https://platform.openai.com/pricing','2026-12-13T00:00:00+00:00'),
('price_openai_gpt_6_3_astra_20261213','mdl_openai_gpt_6_3_astra','USD',8000000,40000000,400000,'2026-12-13T00:00:00+00:00',NULL,'https://platform.openai.com/pricing','2026-12-13T00:00:00+00:00'),
('price_anthropic_claude_haiku_5_5_20261213','mdl_anthropic_claude_haiku_5_5','USD',100000,500000,10000,'2026-12-13T00:00:00+00:00',NULL,'https://platform.claude.com/docs/en/about-claude/pricing','2026-12-13T00:00:00+00:00'),
('price_anthropic_claude_sonnet_5_5_20261213','mdl_anthropic_claude_sonnet_5_5','USD',2000000,10000000,100000,'2026-12-13T00:00:00+00:00',NULL,'https://platform.claude.com/docs/en/about-claude/pricing','2026-12-13T00:00:00+00:00'),
('price_anthropic_claude_opus_5_5_20261213','mdl_anthropic_claude_opus_5_5','USD',4000000,20000000,200000,'2026-12-13T00:00:00+00:00',NULL,'https://platform.claude.com/docs/en/about-claude/pricing','2026-12-13T00:00:00+00:00'),
('price_anthropic_claude_fable_5_2_20261213','mdl_anthropic_claude_fable_5_2','USD',8000000,40000000,200000,'2026-12-13T00:00:00+00:00',NULL,'https://platform.claude.com/docs/en/about-claude/pricing','2026-12-13T00:00:00+00:00'),
('price_google_gemini_4_hydrogen_20261213','mdl_google_gemini_4_hydrogen','USD',1500000,7500000,75000,'2026-12-13T00:00:00+00:00',NULL,'https://cloud.google.com/model-garden/pricing','2026-12-13T00:00:00+00:00'),
('price_google_gemini_4_carbon_20261213','mdl_google_gemini_4_carbon','USD',4000000,20000000,200000,'2026-12-13T00:00:00+00:00',NULL,'https://cloud.google.com/model-garden/pricing','2026-12-13T00:00:00+00:00'),
('price_google_gemini_4_argon_20261213','mdl_google_gemini_4_argon','USD',4000000,20000000,200000,'2026-12-13T00:00:00+00:00',NULL,'https://cloud.google.com/model-garden/pricing','2026-12-13T00:00:00+00:00')
ON CONFLICT(id) DO NOTHING;
