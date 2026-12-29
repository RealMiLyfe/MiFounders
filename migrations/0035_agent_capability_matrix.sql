-- Version the least-privilege founding-agent capability matrix.
-- Only built-in founding agents on the prior static spec version are upgraded.
-- Workspace-authored custom specifications and other versions are untouched.
UPDATE agents
SET spec_version='1.1.0'
WHERE spec_version='1.0.0'
  AND spec_id IN (
    'chief-strategy','venture-research','business-architect','finance',
    'marketing','sales','operations','people','ai-workforce-manager',
    'automation-engineer','governance','business-intelligence'
  );
