-- Refresh the canonical nine LiteLLM aliases with current, exact provider API model IDs.
-- Keep stable MiFounders aliases; provider_model_name is the concrete upstream model.
-- All aliases remain disabled. Reference rates are standard global text-token prices in USD/MTok.
-- Price versions are append-only: close superseded versions and insert new effective versions.

UPDATE model_catalog SET provider_model_name='gpt-6-luna',max_input_tokens=200000 WHERE id='model-openai-economy';
UPDATE model_catalog SET provider_model_name='gpt-6.1-terra',max_input_tokens=200000 WHERE id='model-openai-standard';
UPDATE model_catalog SET provider_model_name='gpt-6.3-astra',max_input_tokens=200000 WHERE id='model-openai-premium';

UPDATE model_catalog SET provider_model_name='claude-haiku-5-5',max_input_tokens=100000 WHERE id='model-anthropic-economy';
UPDATE model_catalog SET provider_model_name='claude-sonnet-5-5',max_input_tokens=1000000 WHERE id='model-anthropic-standard';
UPDATE model_catalog SET provider_model_name='claude-opus-5-5',max_input_tokens=1000000 WHERE id='model-anthropic-premium';

-- These Google Cloud Model Garden rates are Vertex AI global-endpoint rates.
UPDATE model_catalog SET provider_model_name='gemini-4-hydrogen',max_input_tokens=1000000 WHERE id='model-gemini-economy';
UPDATE model_catalog SET provider_model_name='gemini-4-carbon',max_input_tokens=1000000 WHERE id='model-gemini-standard';
UPDATE model_catalog SET provider_model_name='gemini-4-argon',max_input_tokens=1000000 WHERE id='model-gemini-premium';

-- Close currently active prices for the nine stable aliases. Historical rows remain intact.
UPDATE model_price_versions SET effective_to='2026-12-13T19:30:00+00:00'
 WHERE id IN (
  'price-openai-economy-20261210-v2',
  'price-openai-standard-20261210-v3',
  'price-openai-premium-20261210-v2',
  'price-anthropic-economy-20261210-v2',
  'price-anthropic-standard-20261210-v3',
  'price-anthropic-premium-20261210-v3',
  'price-gemini-economy-20261210-v2',
  'price-gemini-standard-20261210-v2',
  'price-gemini-premium-20261210-v2'
 ) AND effective_to IS NULL;
-- The prior Gemini standard price was pre-scheduled to expire on Jan 1, 2027;
-- close it now because the alias now maps to Carbon at the Dec 13 list rate.
UPDATE model_price_versions SET effective_to='2026-12-13T19:30:00+00:00'
 WHERE id='price-gemini-standard-20261210-v2' AND effective_to>'2026-12-13T19:30:00+00:00';

-- A future Gemini standard-tier price was already scheduled for Jan 1, 2027.
-- It now represents Carbon at $4/$20 (not Hydrogen), so correct that not-yet-effective row.
UPDATE model_price_versions
 SET input_micro_usd_per_million=4000000,
     output_micro_usd_per_million=20000000,
     cached_input_micro_usd_per_million=200000
 WHERE id='price-gemini-standard-20270101-v3';

-- OpenAI standard API list prices, USD per 1M tokens.
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-openai-economy-20261213-v3',id,'USD',100000,500000,10000,'2026-12-13T19:30:00+00:00','https://platform.openai.com/pricing/','2026-12-13T19:30:00+00:00'
FROM model_catalog WHERE id='model-openai-economy' AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-openai-economy-20261213-v3');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-openai-standard-20261213-v4',id,'USD',1000000,5000000,50000,'2026-12-13T19:30:00+00:00','https://platform.openai.com/pricing/','2026-12-13T19:30:00+00:00'
FROM model_catalog WHERE id='model-openai-standard' AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-openai-standard-20261213-v4');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-openai-premium-20261213-v3',id,'USD',8000000,40000000,400000,'2026-12-13T19:30:00+00:00','https://platform.openai.com/pricing/','2026-12-13T19:30:00+00:00'
FROM model_catalog WHERE id='model-openai-premium' AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-openai-premium-20261213-v3');

-- Anthropic Claude API list prices, USD per 1M tokens. Haiku's base tier is <=100k input.
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-economy-20261213-v3',id,'USD',100000,500000,10000,'2026-12-13T19:30:00+00:00','https://platform.claude.com/docs/en/about-claude/pricing','2026-12-13T19:30:00+00:00'
FROM model_catalog WHERE id='model-anthropic-economy' AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-anthropic-economy-20261213-v3');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-standard-20261213-v4',id,'USD',2000000,10000000,100000,'2026-12-13T19:30:00+00:00','https://platform.claude.com/docs/en/about-claude/pricing','2026-12-13T19:30:00+00:00'
FROM model_catalog WHERE id='model-anthropic-standard' AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-anthropic-standard-20261213-v4');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-premium-20261213-v4',id,'USD',4000000,20000000,200000,'2026-12-13T19:30:00+00:00','https://platform.claude.com/docs/en/about-claude/pricing','2026-12-13T19:30:00+00:00'
FROM model_catalog WHERE id='model-anthropic-premium' AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-anthropic-premium-20261213-v4');

-- Google Vertex AI Model Garden global endpoint rates, USD per 1M tokens.
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-gemini-economy-20261213-v3',id,'USD',1500000,7500000,75000,'2026-12-13T19:30:00+00:00','https://cloud.google.com/model-garden/pricing','2026-12-13T19:30:00+00:00'
FROM model_catalog WHERE id='model-gemini-economy' AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-gemini-economy-20261213-v3');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,effective_to,source_url,created_at)
SELECT 'price-gemini-standard-20261213-v3',id,'USD',4000000,20000000,200000,'2026-12-13T19:30:00+00:00','2027-01-01T00:00:00+00:00','https://cloud.google.com/model-garden/pricing','2026-12-13T19:30:00+00:00'
FROM model_catalog WHERE id='model-gemini-standard' AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-gemini-standard-20261213-v3');
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-gemini-premium-20261213-v3',id,'USD',4000000,20000000,200000,'2026-12-13T19:30:00+00:00','https://cloud.google.com/model-garden/pricing','2026-12-13T19:30:00+00:00'
FROM model_catalog WHERE id='model-gemini-premium' AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-gemini-premium-20261213-v3');
