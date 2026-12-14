# MiFounders roadmap status addendum — 2026-12-14

## Current integration line
PR #14 / `mifounders/swarm-wave-1` is the validated consolidation branch. PR #1 remains the draft source-import base; merge order is PR #1 first, then PR #14 after review. Do not merge overlapping PR #2/#6/#7/#10/#11/#12/#13 stacks directly because migration numbers conflict.

## Completed in Wave 1
- Persistent job lifecycle, independent approvals, bounded leases, retry/recovery, dead-letter handling and hash-linked job events.
- Worker process heartbeat, health reporting and lease-renewal pulse.
- Six approved/allowlisted tools and metered model gateway plumbing; paid providers remain disabled.
- FIN-1/2/3 financial controls and FIN-4 manual revenue recognition foundation.
- Nine disabled provider aliases and corrected effective-dated reference prices.
- Browser regression, PostgreSQL 17 CI, Docker build and dependency/staging-preflight gates.
- Agent spec v1.1.0 with role-scoped capability grants and stale-job fail-closed behavior.
- Idempotency replay bound to agent spec version, capability, action, scope, requester and payload.

## Still required before v1.0
- Division-specific domain tools and autonomous orchestration policy (the bounded delegation API and parent/child lifecycle are now implemented; the orchestrator still needs to decide and issue delegations).
- A free local/open-weight inference backend when a viable hardware/runtime target is available; no paid provider credentials or activation.
- Architecture ADR resolution: Dropbox docs discuss Next.js, Pydantic AI/LangGraph and Temporal, while later roadmap sections leave workflow technology selection open. Current app is FastAPI + static HTML/JavaScript with a custom database worker.
- Approved hosting target, staging deployment, backups/restore, incident operations, independent security/privacy review, account/workspace deletion and retention, MFA/SSO, accessibility and load testing.
- Live Whop sandbox checkout/webhook/withdrawal drills, legal/accounting review and controlled-beta operations.

## Validation
Run #49359454404 passed SQLite 143, Chromium/local-SMTP browser regression, PostgreSQL 17 143, application/worker Docker build and cleanup on `85642c4bc1dfedc9e58cdf7456c7fef1c58be729`. Security run #49359454379 passed staging preflight and pinned dependency audit. No staging deployment, live provider call, payment movement or beta launch occurred.

## Delegation implementation update

Migration 0036 and the integration branch now include an explicit founding-agent delegation policy, authenticated worker-only child-job creation, same-workspace active-target checks, target capability/action/scope validation, a maximum depth of three and four children per parent. Required children gate parent completion; required-child failure fails the parent. Child creation, parent waiting/completion/failure, approval decisions and cancellation are recorded in the job event chain. Owner/admin cancellation refuses to orphan running descendants.

New API surfaces: `POST /internal/agent-jobs/{job_id}/delegate`, `GET /api/agent-jobs/{job_id}/children`, and `POST /api/agent-jobs/{job_id}/cancel`. The authenticated worker route is the integration point for an orchestrator; autonomous delegation selection is not yet wired into the worker loop.

Exact-head validation for the current delegation wave is running; do not treat it as passed until SQLite, browser, PostgreSQL, Docker and security jobs all complete.
