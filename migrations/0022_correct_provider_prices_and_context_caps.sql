-- Correct the OpenAI economy alias to current GPT-6 Luna standard API pricing.
-- Gemini 4 models have a flat standard price through their 1M context window.
UPDATE model_catalog SET max_input_tokens=1000000
 WHERE provider='google' AND model_name IN ('mifounders-gemini-economy','mifounders-gemini-standard','mifounders-gemini-premium');

UPDATE model_price_versions SET effective_to='2026-12-10T17:30:00+00:00'
 WHERE id='price-openai-economy' AND effective_to IS NULL;

INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-openai-economy-20261210-v2',id,'USD',50000,250000,5000,'2026-12-10T17:30:00+00:00',
 'https://platform.openai.com/pricing/','2026-12-10T17:30:00+00:00'
FROM model_catalog WHERE provider='openai' AND model_name='mifounders-openai-economy'
AND NOT EXISTS(SELECT 1 FROM model_price_versions WHERE id='price-openai-economy-20261210-v2');
