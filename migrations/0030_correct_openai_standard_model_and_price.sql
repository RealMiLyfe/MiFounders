-- Correct the OpenAI standard alias to the currently published GPT-6.2 Sol model.
-- Preserve all prior prices; close the superseded Terra price and append a new effective-dated version.
-- Standard global text-token rates in USD/MTok: input 2.00, output 10.00, cached input 0.10.
UPDATE model_catalog
 SET provider_model_name='gpt-6.2-sol', max_input_tokens=200000
 WHERE id='model-openai-standard';

UPDATE model_price_versions
 SET effective_to='2026-12-13T19:45:00+00:00'
 WHERE id='price-openai-standard-20261213-v4'
   AND effective_to IS NULL;

INSERT INTO model_price_versions(
 id,model_id,currency,input_micro_usd_per_million,
 output_micro_usd_per_million,cached_input_micro_usd_per_million,
 effective_from,source_url,created_at
)
SELECT
 'price-openai-standard-20261213-v5',id,'USD',
 2000000,10000000,100000,
 '2026-12-13T19:45:00+00:00',
 'https://developers.openai.com/api/docs/pricing',
 '2026-12-13T19:45:00+00:00'
FROM model_catalog
WHERE id='model-openai-standard'
 AND NOT EXISTS(
  SELECT 1 FROM model_price_versions
  WHERE id='price-openai-standard-20261213-v5'
 );
