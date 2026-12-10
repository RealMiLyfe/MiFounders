-- Enforce the input-token range covered by each seeded reference price tier.
ALTER TABLE model_catalog
 ADD COLUMN max_input_tokens INTEGER NOT NULL DEFAULT 1000000 CHECK(max_input_tokens>0);

-- Haiku 5.5's seeded base rate is the <=100k input tier.
UPDATE model_catalog SET max_input_tokens=100000 WHERE id='model-anthropic-economy';
-- Gemini 4 reference rates are the <=200k prompt tier.
UPDATE model_catalog SET max_input_tokens=200000 WHERE id IN ('model-gemini-economy','model-gemini-standard','model-gemini-premium');
