-- Preserve provider-reported cache-read tokens so actual model expense uses the correct cached-input rate.
ALTER TABLE ai_usage_settlements
 ADD COLUMN cached_input_tokens INTEGER NOT NULL DEFAULT 0 CHECK(cached_input_tokens>=0);
