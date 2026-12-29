-- Record the concrete provider API model behind each stable LiteLLM alias.
-- All models remain disabled; these are reference prices for approval and budgeting only.
ALTER TABLE model_catalog ADD COLUMN provider_model_name TEXT;

UPDATE model_catalog SET provider_model_name='gpt-6-luna',max_input_tokens=200000
 WHERE id='model-openai-economy';
UPDATE model_catalog SET provider_model_name='gpt-6.1-sol',max_input_tokens=200000
 WHERE id='model-openai-standard';
UPDATE model_catalog SET provider_model_name='gpt-6-astra',max_input_tokens=200000
 WHERE id='model-openai-premium';

UPDATE model_catalog SET provider_model_name='claude-haiku-4-5-20251001',max_input_tokens=200000
 WHERE id='model-anthropic-economy';
UPDATE model_catalog SET provider_model_name='claude-sonnet-5',max_input_tokens=200000
 WHERE id='model-anthropic-standard';
UPDATE model_catalog SET provider_model_name='claude-opus-5',max_input_tokens=200000
 WHERE id='model-anthropic-premium';

UPDATE model_catalog SET provider_model_name='gemini-3.5-flash-lite',max_input_tokens=200000
 WHERE id='model-gemini-economy';
UPDATE model_catalog SET provider_model_name='gemini-3.8-flash',max_input_tokens=200000
 WHERE id='model-gemini-standard';
UPDATE model_catalog SET provider_model_name='gemini-4-carbon',max_input_tokens=200000
 WHERE id='model-gemini-premium';

-- Close the generic reference prices. The OpenAI economy v2 price from migration 0022
-- already reflects GPT-6 Luna's current published short-context rate.
UPDATE model_price_versions SET effective_to='2026-12-10T18:00:00+00:00'
 WHERE id IN ('price-openai-standard','price-openai-premium',
              'price-anthropic-economy','price-anthropic-standard','price-anthropic-premium',
              'price-gemini-economy','price-gemini-standard','price-gemini-premium')
   AND effective_to IS NULL;

-- USD per 1M tokens -> integer micro-USD per 1M tokens.
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-openai-standard-20261210-v3',id,'USD',1000000,5000000,50000,'2026-12-10T18:00:00+00:00',
 'https://platform.openai.com/pricing/','2026-12-10T18:00:00+00:00'
FROM model_catalog WHERE id='model-openai-standard';
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-openai-premium-20261210-v2',id,'USD',5000000,25000000,500000,'2026-12-10T18:00:00+00:00',
 'https://platform.openai.com/pricing/','2026-12-10T18:00:00+00:00'
FROM model_catalog WHERE id='model-openai-premium';

INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-economy-20261210-v2',id,'USD',1000000,5000000,100000,'2026-12-10T18:00:00+00:00',
 'https://platform.claude.com/docs/en/about-claude/pricing','2026-12-10T18:00:00+00:00'
FROM model_catalog WHERE id='model-anthropic-economy';
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-standard-20261210-v2',id,'USD',2000000,10000000,200000,'2026-12-10T18:00:00+00:00',
 'https://platform.claude.com/docs/en/about-claude/pricing','2026-12-10T18:00:00+00:00'
FROM model_catalog WHERE id='model-anthropic-standard';
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-premium-20261210-v2',id,'USD',5000000,25000000,500000,'2026-12-10T18:00:00+00:00',
 'https://platform.claude.com/docs/en/about-claude/pricing','2026-12-10T18:00:00+00:00'
FROM model_catalog WHERE id='model-anthropic-premium';

INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,effective_to,source_url,created_at)
SELECT 'price-gemini-economy-20261210-v2',id,'USD',300000,2500000,30000,'2026-12-10T18:00:00+00:00',NULL,
 'https://ai.google.dev/gemini-api/docs/pricing','2026-12-10T18:00:00+00:00'
FROM model_catalog WHERE id='model-gemini-economy';
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,effective_to,source_url,created_at)
SELECT 'price-gemini-standard-20261210-v2',id,'USD',750000,3750000,75000,'2026-12-10T18:00:00+00:00','2027-01-01T00:00:00+00:00',
 'https://ai.google.dev/gemini-api/docs/pricing','2026-12-10T18:00:00+00:00'
FROM model_catalog WHERE id='model-gemini-standard';
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,effective_to,source_url,created_at)
SELECT 'price-gemini-standard-20270101-v3',id,'USD',1500000,7500000,150000,'2027-01-01T00:00:00+00:00',NULL,
 'https://ai.google.dev/gemini-api/docs/pricing','2026-12-10T18:00:00+00:00'
FROM model_catalog WHERE id='model-gemini-standard';
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-gemini-premium-20261210-v2',id,'USD',4000000,20000000,200000,'2026-12-10T18:00:00+00:00',
 'https://ai.google.dev/gemini-api/docs/pricing','2026-12-10T18:00:00+00:00'
FROM model_catalog WHERE id='model-gemini-premium';
