# Marketing Studio — Campaign Lifecycle

## Scope

This wave adds first-party, workspace-scoped campaign records and a controlled internal review lifecycle. It reuses the existing MiFounders app, authentication, workspace membership, database migration system, audit events and UI patterns.

## Campaign record

Each campaign stores:
- Name and objective.
- Audience description only; no audience list is imported or uploaded.
- Planned channels (website, email, social, paid ads, events, partner, other).
- Draft content and a measurement plan.
- Creator/updater, timestamps, current state and review metadata.

The record is a planning artifact, not evidence of campaign delivery or performance.

## Lifecycle

`draft → in_review → approved`

A reviewer may instead request changes:

`in_review → changes_requested → draft edits → in_review`

An owner/admin who did not create the campaign must record the review decision. Review notes are retained. Campaigns may be archived outside the in-review state; archived records cannot be edited.

## Permissions and audit

- Campaign reads require workspace membership.
- Create/edit/archive operations require workspace owner/admin.
- A workspace editor may submit a draft for review.
- Review requires owner/admin and rejects self-review.
- Creation, updates, submission, review and archive transitions emit workspace audit events.
- Campaigns are tenant-scoped by `workspace_id`; the migration adds a workspace/status index.

## Explicitly not included

- No email sending, social posting, website publishing, paid-ad spend, audience sync, tracking pixels, CRM export or third-party channel integration.
- Approval means internal review of a brief only; it is not publication authorization for an external service.
- No new agent queue, workflow runner, payment path, model provider or Arena AI integration.
- Existing division workflow jobs remain the route for optional AI-generated campaign drafts; the campaign record is the durable human-managed work item.

## Acceptance checks

The test suite covers campaign creation, deduplicated channel selection, workspace-scoped reads, submission, self-review denial, requested changes, editing, resubmission, independent approval, archive lockout, invalid channel rejection and audit events on the lifecycle.
