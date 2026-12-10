-- Align Anthropic's standard and premium aliases with the current stable API catalog.
-- Keep the cheaper Haiku 4.5 tier as an explicitly pinned, supported economy option.
-- All catalog rows remain disabled; this migration does not enable provider dispatch.
UPDATE model_catalog SET provider_model_name='claude-sonnet-5-5'
 WHERE id='model-anthropic-standard';
UPDATE model_catalog SET provider_model_name='claude-opus-5-5'
 WHERE id='model-anthropic-premium';

UPDATE model_price_versions
   SET effective_to='2026-12-10T20:30:00+00:00'
 WHERE id IN ('price-anthropic-standard-20261210-v2','price-anthropic-premium-20261210-v2')
   AND effective_to IS NULL;

-- Official standard text-token rates: Sonnet 5.5 $2/$10; Opus 5.5 $4/$20 per MTok.
-- Cached-input rates use the published model-specific cache-hit prices.
INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-standard-20261210-v3',id,'USD',2000000,10000000,100000,'2026-12-10T20:30:00+00:00',
 'https://platform.claude.com/docs/en/models/overview','2026-12-10T20:30:00+00:00'
FROM model_catalog WHERE id='model-anthropic-standard';

INSERT INTO model_price_versions(id,model_id,currency,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at)
SELECT 'price-anthropic-premium-20261210-v3',id,'USD',4000000,20000000,200000,'2026-12-10T20:30:00+00:00',
 'https://platform.claude.com/docs/en/models/overview','2026-12-10T20:30:00+00:00'
FROM model_catalog WHERE id='model-anthropic-premium';
