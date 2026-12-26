# Business Builder — Operating Blueprints

## Scope
Business Builder now provides an operating blueprint attached to an existing business record. It complements Venture Studio's opportunity-validation brief and does not create a second business or venture registry.

## Blueprint sections
- Customer segments
- Channels
- Revenue model
- Cost drivers
- Key activities and resources
- Delivery model
- Dependencies and constraints
- Operating objectives

## Controls
- Migration 0042 follows 0041 and creates one blueprint per existing business.
- Reads require workspace membership; writes require owner/admin access.
- Create/update actions are recorded in the existing audit stream.
- Workspace export includes operating blueprints.
- The UI reuses the existing Business Builder division and business records.

## Explicit limits
The blueprint is a planning record, not a financial forecast, legal or regulatory certification, or authorization to spend. It does not initiate customer outreach, payments, procurement, external integrations, or AI execution. Do not store sensitive personal information in free-text fields.
