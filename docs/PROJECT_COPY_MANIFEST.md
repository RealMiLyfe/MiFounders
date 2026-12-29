# Project copy manifest — 2026-12-08

This manifest describes the current local `/home/user/MiFounders` working tree. It is **not** a manifest for the older m0010 archive or for the separate upstream m0011 archive. A fresh safe working-copy archive has been built from the reconciled tree.

## Current working tree includes

- Current source, migrations, tests, scripts, static assets and official logo.
- Documentation including roadmap, deferred-work register, validation evidence, private beta runbook, and current Freebuff handoff prompt.
- GitHub Actions workflow and deployment/configuration examples.
- Unreleased `0.9.0-dev` implementation through local migration 0012: `0012_pending_invitation_uniqueness.sql` (duplicate cleanup plus a partial unique index for pending invitations). Local migration 0010 remains `0010_task_comments.sql` and must not be replaced by the upstream archive's conflicting `0010_task_notes.sql`.
- Business milestones, task dependencies and filters, project status history, race-safe invitation handling, audited workspace rename, contact/opportunity inline edit, generic 500 responses and accessible loading/error/read-only states are in the tree. The latest recorded checks are **58** SQLite tests passing and SQLite upgrade smoke through **0012**; see `docs/IMPLEMENTATION_LEDGER.md` and the latest addendum in `docs/VALIDATION-v0.2-followup.md`. The scripted Chromium smoke was not rerun because the `playwright` module is absent; manual Chromium checks of the new detail/edit flows passed.

## Current archive status

- `MiFounders-project-copy-2026-12-09-v0.9.0-dev-m0012-r2.zip` is the current safe working copy; its companion `.sha256` file provides the checksum. `MiFounders-m0012-r2-changes.diff` is the unified change summary against the m0012 archive.
- `MiFounders-project-copy-2026-12-09-v0.9.0-dev-m0012.zip` is the base this copy was built from. Keep it for provenance.
- `MiFounders-0.9.0-dev-m0011-local-working-snapshot.zip` is the base this copy was built from. Keep it for provenance.
- The older `MiFounders-project-copy-2026-12-08-v0.9.0-dev-m0010-working-snapshot.zip` describes a prior tree and is stale. Do not provide it to Freebuff.
- The upstream m0011 ZIP is a reference, not a drop-in replacement: its migration 0010 conflicts with local task-comment migration 0010 and its UI differs.

## Excluded from any safe archive

- `.git/` internals and credentials.
- Local database files (`*.sqlite`, `*.sqlite3`, `*.db` and SQLite journals), which may contain test/account data; include schema migrations only.
- Secrets/environment files (`.env*`, except a deliberately sanitized example), cookies, token values, caches, bytecode, dependency directories, and generated test artifacts.
- Browser binaries and external test-provider data.

## Status and evidence boundary

The current tree and archive are private working material, **not a release** and **not beta-ready**. Latest local checks are 53 SQLite tests, migration smoke through 0012, JavaScript syntax, Python compilation, and `pip check`. Browser workflows were not rerun (no Chromium here). PostgreSQL through 0012, CI execution, Docker/Compose, staging, accessibility/security/privacy review, complete deletion/retention, operations drills, and beta-support gates remain open. The optional AI gateway is disabled by default; no provider was selected, configured, or contacted. Workflow plans are not dispatched; no agents/tools or external actions execute. No public share links or permissions are created by this file.