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
- Division-specific domain tools and broader orchestration policy. Founder HQ now dispatches up to four explicit, allowlisted specialist tasks as approval-gated child jobs, enforces source/target capabilities and idempotency, waits for required children, and consolidates their results. Autonomous specialist-plan generation and additional division-specific orchestrators remain future work.
- A free local/open-weight inference backend when a viable hardware/runtime target is available; no paid provider credentials or activation.
- Architecture ADR resolution: Dropbox docs discuss Next.js, Pydantic AI/LangGraph and Temporal, while later roadmap sections leave workflow technology selection open. Current app is FastAPI + static HTML/JavaScript with a custom database worker.
- Approved hosting target, staging deployment, backups/restore, incident operations, independent security/privacy review, account/workspace deletion and retention, MFA/SSO, accessibility and load testing.
- Live Whop sandbox checkout/webhook/withdrawal drills, legal/accounting review and controlled-beta operations.

## Validation
Run #49359454404 passed SQLite 143, Chromium/local-SMTP browser regression, PostgreSQL 17 143, application/worker Docker build and cleanup on `85642c4bc1dfedc9e58cdf7456c7fef1c58be729`. Security run #49359454379 passed staging preflight and pinned dependency audit. No staging deployment, live provider call, payment movement or beta launch occurred.

## Delegation implementation update

Migration 0036 and the integration branch now include an explicit founding-agent delegation policy, authenticated worker-only child-job creation, same-workspace active-target checks, target capability/action/scope validation, a maximum depth of three and four children per parent. Required children gate parent completion; required-child failure fails the parent. Child creation, parent waiting/completion/failure, approval decisions and cancellation are recorded in the job event chain. Owner/admin cancellation refuses to orphan running descendants.

New API surfaces: `POST /internal/agent-jobs/{job_id}/delegate`, `GET /api/agent-jobs/{job_id}/children`, and `POST /api/agent-jobs/{job_id}/cancel`. The approved Founder HQ workflow now accepts an explicit bounded `specialist_tasks` plan and dispatches model-analysis child jobs with stable idempotency keys. Required child results are consolidated into the parent job. Chief Strategy and AI Workforce Manager carry the explicit `agent.delegate` grant; the runtime rechecks it. Specialist jobs remain separately approval-gated, and no paid provider is activated. Other divisions still need their own routing/orchestration policies; this does not amount to unrestricted autonomous planning.

Exact-head validation for the current delegation wave is running; do not treat it as passed until SQLite, browser, PostgreSQL, Docker and security jobs all complete.

## 2026-12-14 — All-division controlled orchestration

- Added deterministic, policy-generated specialist plans for all 12 division workflows. Plans select up to four mapped specialist roles, use bounded objective/metadata context, and do not call a model.
- Granted agent.delegate to all 12 founding agents and replaced broad target lists with division-specific allowlists.
- Child jobs continue to use agent.model.execute, require separate owner/admin approval, and are idempotent by parent/target. Inactive mapped specialists are surfaced as unavailable rather than fabricated.
- Added cross-division integration coverage and documentation that policy generation is deterministic, not LLM inference.
