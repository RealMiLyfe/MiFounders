-- Seed the first verified provider catalog with disabled model rows and versioned reference prices.
-- Models remain disabled and prices unapproved until an operator verifies account access and approves them.
-- All rates are USD per 1M tokens converted to integer micro-USD per 1M tokens.
-- Source snapshots checked 2026-12-10; update by adding new price versions, never editing old versions.
INSERT INTO model_catalog(id,provider,model_name,model_tier,status,data_policy,created_at) VALUES
 ('model-openai-economy','openai','mifounders-openai-economy','economy','disabled','standard','2026-12-10T00:00:00+00:00'),
 ('model-openai-standard','openai','mifounders-openai-standard','standard','disabled','standard','2026-12-10T00:00:00+00:00'),
 ('model-openai-premium','openai','mifounders-openai-premium','advanced','disabled','standard','2026-12-10T00:00:00+00:00'),
 ('model-anthropic-economy','anthropic','mifounders-anthropic-economy','economy','disabled','standard','2026-12-10T00:00:00+00:00'),
 ('model-anthropic-standard','anthropic','mifounders-anthropic-standard','standard','disabled','standard','2026-12-10T00:00:00+00:00'),
 ('model-anthropic-premium','anthropic','mifounders-anthropic-premium','advanced','disabled','standard','2026-12-10T00:00:00+00:00'),
 ('model-gemini-economy','google','mifounders-gemini-economy','economy','disabled','standard','2026-12-10T00:00:00+00:00'),
 ('model-gemini-standard','google','mifounders-gemini-standard','standard','disabled','standard','2026-12-10T00:00:00+00:00'),
 ('model-gemini-premium','google','mifounders-gemini-premium','advanced','disabled','standard','2026-12-10T00:00:00+00:00')
ON CONFLICT(provider,model_name) DO NOTHING;

INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-openai-economy',id,'USD',100000,500000,10000,'2026-12-10T00:00:00+00:00','https://platform.openai.com/pricing/','2026-12-10T00:00:00+00:00'
FROM model_catalog WHERE provider='openai' AND model_name='mifounders-openai-economy'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-openai-economy');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-openai-standard',id,'USD',2000000,10000000,100000,'2026-12-10T00:00:00+00:00','https://platform.openai.com/pricing/','2026-12-10T00:00:00+00:00'
FROM model_catalog WHERE provider='openai' AND model_name='mifounders-openai-standard'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-openai-standard');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-openai-premium',id,'USD',8000000,40000000,400000,'2026-12-10T00:00:00+00:00','https://platform.openai.com/pricing/','2026-12-10T00:00:00+00:00'
FROM model_catalog WHERE provider='openai' AND model_name='mifounders-openai-premium'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-openai-premium');

INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-economy',id,'USD',100000,500000,10000,'2026-12-10T00:00:00+00:00','https://platform.claude.com/docs/en/about-claude/pricing','2026-12-10T00:00:00+00:00'
FROM model_catalog WHERE provider='anthropic' AND model_name='mifounders-anthropic-economy'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-anthropic-economy');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-standard',id,'USD',2000000,10000000,100000,'2026-12-10T00:00:00+00:00','https://platform.claude.com/docs/en/about-claude/pricing','2026-12-10T00:00:00+00:00'
FROM model_catalog WHERE provider='anthropic' AND model_name='mifounders-anthropic-standard'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-anthropic-standard');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-premium',id,'USD',4000000,20000000,200000,'2026-12-10T00:00:00+00:00','https://platform.claude.com/docs/en/about-claude/pricing','2026-12-10T00:00:00+00:00'
FROM model_catalog WHERE provider='anthropic' AND model_name='mifounders-anthropic-premium'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-anthropic-premium');

INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-gemini-economy',id,'USD',1500000,7500000,75000,'2026-12-10T00:00:00+00:00','https://ai.google.dev/gemini-api/docs/pricing','2026-12-10T00:00:00+00:00'
FROM model_catalog WHERE provider='google' AND model_name='mifounders-gemini-economy'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-gemini-economy');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-gemini-standard',id,'USD',3000000,15000000,150000,'2026-12-10T00:00:00+00:00','https://ai.google.dev/gemini-api/docs/pricing','2026-12-10T00:00:00+00:00'
FROM model_catalog WHERE provider='google' AND model_name='mifounders-gemini-standard'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-gemini-standard');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-gemini-premium',id,'USD',4000000,20000000,200000,'2026-12-10T00:00:00+00:00','https://ai.google.dev/gemini-api/docs/pricing','2026-12-10T00:00:00+00:00'
FROM model_catalog WHERE provider='google' AND model_name='mifounders-gemini-premium'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-gemini-premium');
