-- Record the irreversible boundary before a provider request leaves the application.
-- A retry may reclaim a reservation only if dispatch was never started.
ALTER TABLE ai_model_requests ADD COLUMN dispatch_started_at TEXT;
