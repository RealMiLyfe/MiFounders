# Freebuff handoff prompt — MiFounders 0.9.0-dev

**Project copy to attach to Freebuff:** `MiFounders-project-copy-2026-12-09-v0.9.0-dev-m0012-r2.zip` (fresh local working-copy archive; its companion `.sha256` file verifies it). Do **not** use the older `m0010` snapshot or the upstream m0011 archive as the source of truth: this local tree has its own migration 0010 (`0010_task_comments.sql`) and migration 0011. The archive excludes `.git`, local databases, secrets, caches, and generated artifacts.

---

You are continuing engineering work on **MiFounders**, an unreleased `0.9.0-dev` founder-operations web app. The owner wants all feasible, self-contained implementation through the v0.9 target completed; defer only items that genuinely require an owner policy choice, external service/credentials, authorized operator, or independent qualified reviewer. Work in the supplied current project tree. Do not publish, deploy, invite beta participants, or claim beta/production readiness.

## First: verify this exact tree

1. Read `README.md`, `DO_LATER.md`, `docs/ROADMAP.md`, `docs/IMPLEMENTATION_LEDGER.md`, `docs/PRIVATE_BETA_RUNBOOK.md`, `docs/VALIDATION-v0.2-followup.md`, `docs/DEPLOYMENT.md`, `docs/SECURITY.md`, `docs/WORKFLOW_REQUIREMENTS.md`, `docs/AI_MODEL_GATEWAY.md`, and `docs/PROJECT_COPY_MANIFEST.md`.
2. Inspect Git status/diff and actual migrations; local migration 0010 is `0010_task_comments.sql`, and local 0011 is `0011_milestones_dependencies_history.sql`. Never replace the tree wholesale with the conflicting m0011 archive.
3. Re-run `python -m pytest -q`, `python scripts/sqlite_upgrade_smoke.py`, `python scripts/controlled_account_flow_smoke.py`, `node --check app/static/app.js`, `node --check app/static/account-action.js`, `python -m compileall -q app tests scripts`, `git diff --check`, and `pip check`. Preserve raw output and exit codes. Current known local result before this handoff: 58 tests passed (one upstream deprecation warning); SQLite migration smoke through 0011 passed; controlled Chromium/local-SMTP smoke passed dependency add/remove and task filters, milestones/business history, project status history, SOP revision, account/email, planning/workflow/search, CRM deletion, governance/export/session, invitation/member leave, and 390px layout with zero uncaught page errors. JavaScript syntax, Python compilation, `git diff --check`, and `pip check` passed.
4. Probe available Python/Node/browser, Docker/Compose, and PostgreSQL tools/services before deciding what can be verified. Prior probe found no Docker/Compose executable or local PostgreSQL server/listener; check again without installing services or requesting secrets.

## Continue all feasible repository-only work

Treat `DO_LATER.md` as the master deferred-work register. Cross-check every item against roadmap milestones v0.2–v1.0, beta runbook, API/security/deployment docs, workflow requirements and AI gateway docs. Ensure every not-done item remains present with an owner category: repo engineering, owner decision, operator/infrastructure, or independent human review. Do not silently drop v0.8/v0.9/v1.0 release gates, and do not mark an item done based on documentation alone.

The latest tree already has business milestones, task comments/notes and lifecycle controls, dependency add/remove with cycle/tenant checks, status/assignee/priority/due-date filters, project status history, project/SOP records, and browser smoke coverage. Verify the implementation and tests before extending them. Prioritize remaining safe, clear work: concurrent invitation create/accept/revoke race coverage; robust permission/tenant/migration/export/failure-path tests; linked detail/edit and consistent loading/error/read-only states; onboarding/workspace UX; supported division workflows; and keyboard/accessibility checks that can be honestly run locally. Existing-account invitation acceptance, expired-invitation rejection, replay, task dependencies/filters, and current browser flows already have regression coverage; confirm rather than duplicate. Fix real defects and update tests/docs. Do not spend effort redoing already-passing work unless the latest rerun reveals a regression.

Do not fabricate finance, integrations, performance metrics, AI execution, or external side effects. Preserve the local inline task-note UX and other user-facing behavior. Do not guess semantics for account/workspace deletion, retention/deletion propagation, email change, MFA/SSO, legal/privacy text, PostgreSQL RLS, provider/data policy, integrations, or workflow execution; document options and identify the human decision owner.

## Checks that require external authority or infrastructure

Probe and test only what is present and authorized. If unavailable, record the exact missing executable/service/permission and the next safe command. Do not convert local SQLite tests into PostgreSQL evidence. GitHub Actions requires repository access and an actual run; PostgreSQL/Compose/staging/production SMTP require an available controlled environment and approved credentials; TLS/proxy/deployment requires an authorized operator; independent security/privacy/accessibility review requires qualified reviewers; beta terms/cohort/support and go/no-go require explicit owner/human approval. Never ask for production secrets in chat or create cloud resources.

## Safety and release boundary

- This is a development tree, **not** authorization to release, deploy publicly, create share links, contact real users, recruit testers, or process real customer data.
- Keep the model adapter disabled unless provider choice, contract/data-processing terms, allowed data classes, privacy notice/consent, budget and explicit authorization are established. Never send project data to an external model. No agents/tools/worker execute in this build.
- Do not expose or commit secrets, `.env`, local databases, cookies, token values, or personal data. Do not make destructive data changes or overwrite unrelated user files.
- Keep the released v0.1/v0.2 artifacts unchanged. Retain `0.9.0-dev` and beta status **NO-GO**. Green local checks do not prove external, security, operational, beta, or production readiness.

## Required final handoff

Give a concise but complete evidence-based report: commands/results and any warning/failure; files/features changed; defects fixed; exact services/browsers/security areas tested; exact unavailable services/permissions and next commands; open repository tasks; owner decisions, operator tasks and independent-review gates; and status. Keep `DO_LATER.md`, roadmap, ledger, runbook, validation report, manifest, README, and this prompt synchronized. Do not prepare/publish an archive unless requested; if a fresh one is requested, exclude local DB/secrets and provide its checksum. Never say “complete,” “beta-ready,” or “production-ready” unless the documented gates have actually passed.