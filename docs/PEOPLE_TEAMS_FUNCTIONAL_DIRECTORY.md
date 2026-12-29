# People & Teams — Functional Directory and Team Assignments

## Purpose

Give People & Teams real workspace operations using existing verified organization members. This is a functional directory and team-structure tool, not an HRIS.

## Reused foundations

- Existing users and organization memberships remain the source of truth for identity and application access.
- Existing workspace role checks continue to determine who can read and change records.
- Existing invitations and membership lifecycle remain in Legal & Governance.
- Existing task assignment remains in Operations Center.
- Existing audit event stream and workspace export are reused.

## New records

- Workspace teams: name, purpose, creator, timestamps and archive state.
- Team assignments: existing organization member, functional title, descriptive team role (lead/member/observer), responsibilities, assigning user and timestamps.
- One lead maximum per team; duplicate assignment to the same team is rejected.
- Team assignment targets must already be members of the workspace's organization.

## Permission boundary

Team roles and responsibility statements are organizational metadata only. They do not grant permissions, elevate application access, or override owner/admin/member/viewer workspace roles. Viewers can read; non-viewer workspace members can manage teams and assignments under the existing editor permission check.

## Lifecycle and privacy

- Teams can be created, edited, assigned, unassigned and archived.
- Archived teams remain visible in history and cannot be edited or receive new assignments.
- When a person is removed from an organization or leaves it, active team assignments across that organization are removed and audited. The account and other workspace records are not deleted.
- Workspace export includes teams and assignment history.
- Every team and assignment change emits a workspace audit event.

## Explicit exclusions

No payroll, employment status, compensation, performance scoring, attendance, time tracking, applicant tracking, medical data, or HR compliance claims. No new identity store, permission system, external directory sync, email/notification integration or AI provider.

## Acceptance coverage

Tests cover creation, assignment, lead uniqueness, edit, read-only access, cross-organization assignment denial, membership-removal cleanup, audit history, archive lockout and workspace export. Controlled browser smoke covers team creation and assigning an existing workspace member without changing their access role.
