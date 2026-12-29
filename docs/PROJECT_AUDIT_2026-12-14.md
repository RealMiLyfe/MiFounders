# MiFounders whole-project audit — 2026-12-14

## Executive finding
The project has substantial implemented functionality, but its GitHub history is split across two incompatible integration lines. The next task is consolidation and validation, not another parallel feature branch. Do not merge the lines unchanged: they reuse migration numbers for different schemas.

This audit is based on live branch/PR metadata, changed-file inventories, source files, workflow results, and workflow logs inspected on 2026-12-14. It is not evidence of staging or production deployment.

## Repository and branch inventory
- 15 branches were visible: main, the import baseline, and 13 feature/workstream branches.
- 9 open draft PRs were visible: #1, #2, #6, #7, #10, #11, #12, #13, #14.
- PR #2 is the persistent AI Workforce/finance line, based on the import baseline.
- PR #6 (staging gates) and PR #7 (credit lots) are based on PR #2.
- PR #10 (FIN-4 revenue recognition) is stacked on PR #7.
- PR #11 (worker liveness) is stacked on PR #10.
- PR #12 (lease renewal) is stacked on PR #11.
- PR #13 (browser regression) is based on PR #2.
- PR #14 (swarm-wave-1) is a separate 71-file / 7,100-addition integration line based directly on the import baseline. It independently includes metered agent dispatch, browser regression, credit lots, staging gates and security workflow.

The branches are not one linear stack. PR #14 does not include the later PR #2 catalog corrections, FIN-4 revenue ledger, or PR #11/#12 worker heartbeat/lease pulse.

## Critical migration collision — do not merge as-is
The same numbered migration paths have different meanings across active branches:

| Migration | PR #2 line | PR #14 line | Other stacked line |
|---|---|---|---|
| 0028 | Current Anthropic aliases | Current Anthropic aliases | PR #7 uses 0028 for credit lots |
| 0029 | Provider catalog refresh | Agent model output receipts | PR #10 uses 0029 for FIN-4 revenue events |
| 0030 | OpenAI model/price correction | Credit lots and expiry | PR #11 uses 0030 for worker heartbeat |

The migration runner records applied versions. Reusing a version for a different schema is unsafe: an installation that recorded one version may skip the other schema. Select one canonical sequence and give every distinct migration a unique, monotonically increasing number. Preserve already-released migration files; add forward-only migrations rather than rewriting applied history.

Recommended consolidation: retain the credit-lot schema once after semantic comparison; retain agent-output receipts once; add provider catalog/price corrections, FIN-4 revenue events and worker heartbeat as unique forward migrations; update migration-count, catalog-count and historical-price assertions together.

## Validation evidence

### PR #14 — strongest integrated validation observed
- Exact head: `bfe453b6377697e6cdea5a0ad32d1194d78ddc82`.
- Full run #48648979801 passed SQLite, controlled Chromium + local SMTP browser smoke, PostgreSQL 17, and application/worker Docker build.
- Security run #48648979721 passed pinned dependency audit and staging-preflight/AI-approval tests.
- This validates PR #14 at that head only. It does not validate a merge with PR #2/#7/#10/#11/#12 or prove staging deployment.

### PR #2 — current head not validated
- Exact head: `b628734b2b6ac24cf2c6538c6c44e0fbf7ff993f`.
- Latest associated push run #49154299221 ended in `startup_failure` before jobs were created. No successful exact-head full suite was found in the inspected run results.
- Older green runs do not prove this head.

### PR #13 — known failure
- Exact head: `9dc25e445994328470360a2e676426654e940b3e`.
- Run #48641106945 failed in SQLite before browser/PostgreSQL/Docker.
- Two assertions failed: provider-price row count expected 19 but actual was 21; Anthropic Sonnet cached-input price expected 100,000 micro-USD but seeded value was 200,000.
- PR #14's separate later green browser run does not retroactively validate PR #13 or PR #2's catalog branch.

### Stacked PRs #6/#7/#10/#11/#12
Their inspected exact-head test runs passed individually: #48623079279, #48623895539, #48625887501, #48626141013, and #48635250074. These are branch-local validations, not validation of the combined stack or a merge with PR #14.

## Product and code audit

### Implemented on PR #14
- FastAPI same-origin app, SQLite/PostgreSQL adapters, ordered migrations, account/session/CSRF protections, workspace authorization and audit records.
- 12 versioned founding-agent specifications and 12 division workflow definitions.
- Persistent workspace-scoped jobs, independent owner/admin approvals, leases, retries/recovery, dead-letter state, and job event hash chain.
- Six registered tools: task creation, workflow drafting, metered model analysis, and bounded workspace task/project/SOP reads.
- Tool dispatcher rechecks agent version, capability grants, action/data scope, approval, worker lease and tool allowlist.
- FIN-1 double-entry ledger; FIN-2 model usage metering/budget reservation; FIN-3 prepaid credit reserve/capture/release.
- LiteLLM agent gateway reserves budget/credits before dispatch, settles provider-reported usage, posts expense to FIN-1, and stores job-keyed output receipts to prevent redispatch on retry.
- Source-aware credit lots, zero-default subscription allowance amounts, expiry and source-specific refund/reconciliation handling.
- Invite-only beta admission controls, verified-email/TLS SMTP staging preflight, browser regression and dependency audit.
- Whop integration remains sandbox-only in code; no live sandbox drill or production payment movement is evidenced.

### Implemented on separate PR stacks, not yet consolidated into PR #14
- PR #10: FIN-4 advertising/marketplace/venture revenue recognition journal events.
- PR #11: worker process heartbeat and health endpoint.
- PR #12: background worker lease renewal/pulse for long-running work.
- PR #2: latest provider ID/price corrections, including migration 0030.
- PR #13: browser/account-flow changes, but its exact-head run failed.

### Important gap under the no-paid-provider decision
The PR #14 agent model gateway is a LiteLLM/provider HTTP path requiring a model API key, enabled catalog entry, budgets and prepaid credits. It is not a free local inference backend. The deterministic workflow/task tools remain usable; model generation cannot provide real LLM output while provider execution is disabled. Do not describe deterministic execution as AI inference.

Keep paid-provider catalog entries disabled. Do not create paid accounts or credentials. FIN-1/FIN-2/FIN-3 remain authoritative; do not create fake usage, expenses or revenue. A future local/open-weight backend must be a separate explicit backend with resource/cost policy and must not masquerade as a metered paid-provider call.

## Release and operational gaps
- No staging deployment or controlled beta is evidenced.
- No live provider calls, live Whop sandbox checkout/webhook/withdrawal drill, or production money movement is evidenced.
- No backup/PITR restore drill, incident drill, independent security/privacy review, load test, or cross-browser/accessibility sign-off is evidenced.
- Complete account/workspace deletion and retention/deletion propagation remain gaps.
- MFA/SSO and broader account security capabilities remain incomplete.
- Branch protection/required checks and secret-scanning/Dependabot settings need owner-level verification.
- Staging requires real PostgreSQL, HTTPS origin, verified email and transactional SMTP. Passing preflight tests is not deployment proof.
- A MiFounders-only Vercel deployment target has not been verified as approved.

## Correct continuation order
1. Freeze feature additions on competing branches; select one integration branch and migration authority.
2. Consolidate PR #14 with PR #2 catalog corrections and PR #7/#10/#11/#12 additions. Resolve migration collisions using forward-only unique migrations; do not rewrite released migrations.
3. Update migration/catalog/price tests and run SQLite + PostgreSQL 17 + browser smoke + Docker + dependency audit on the exact consolidated head.
4. Keep paid model dispatch disabled. Add an optional local/open-weight adapter only when a viable runtime/hardware target exists; deterministic workflows remain the no-cost baseline.
5. Complete worker heartbeat/lease recovery, FIN-4 integration and reconciliation tests on the consolidated head.
6. Run staging only after an authorized MiFounders-only target, PostgreSQL, TLS, SMTP, backups and operational owner are confirmed.
7. Keep controlled beta closed until staging drills, security/privacy review, deletion/retention policy and release sign-off are complete.

## Scope and financial invariants
All work applies only to the standalone MiFounders repository. Do not change MiLyfe runtime/services or unrelated projects. Preserve FIN-1 as the authoritative double-entry ledger, FIN-2 as the authoritative model cost meter, and FIN-3 as the prepaid credit control. Do not fabricate provider spend, subscription allowance amounts, ad revenue, marketplace commission, venture revenue, refunds or payments.


## Post-audit continuation actions (same integration branch)

After the initial audit, worker operations and FIN-4 were ported into `mifounders/swarm-wave-1` without reusing migration numbers:
- `0031_agent_worker_heartbeats.sql`: heartbeat persistence, owner/admin telemetry endpoint, container healthcheck.
- `0032_monetization_revenue_events.sql`: FIN-4 recognition records and balanced journal linkage.
- Worker lease renewal runs on a bounded background pulse; a lost lease prevents successful job completion.
- Added heartbeat/health, worker lease pulse, revenue ledger and API/dashboard tests.
- These code/doc commits are not yet validated by an exact-head workflow run. The earlier PR #14 green runs apply only to the prior head. A local clone could not be obtained in this environment, so no local test pass is claimed.


### Integration validation correction
- The first CI run after porting worker operations and FIN-4, run #49355022675, failed during test collection because the new finance-dashboard query block had an indentation error in `app/main.py`.
- The exact error was corrected in commit `3afba8fd83646c47d7c38cf8020f643b2be21abf`.
- No test, browser, PostgreSQL, or Docker stage ran on the failed attempt. A successful exact-head run on the corrected commit is still required; do not treat the earlier PR #14 green run as validation of these additions.


### Further consolidation after the first CI correction
- Forward-only catalog migrations `0033_current_provider_catalog_refresh.sql` and `0034_correct_openai_standard_model_and_price.sql` are now on this line. The sequence is 0001–0034. They refresh the nine stable provider aliases and effective-dated reference prices, correct OpenAI Standard to GPT-6.2 Sol, and retain all models disabled.
- The LiteLLM example now routes Google through Vertex AI (not the Gemini Developer API), matching the documented Vertex price basis.
- The metered agent gateway now loads each founding-agent's trusted role, mission, instructions, skills, context/memory policy, expected outputs and success criteria from `founding_agents.json`; it rejects unknown or version-mismatched specs before reservation/dispatch. This removes the prior generic-prompt-only gap.
- FIN-4 collected revenue uses a dedicated monetization settlement clearing account (1020), not the Whop clearing account. Venture `approval_reference` is currently a bounded owner/admin-supplied reference string; the application does not yet verify an executed contract or external approval record. Keep this recognition foundation manual and do not imply legal/contract validation.
- Current exact branch head after these changes is being held for CI verification. The only observed run for the integration additions (#49355022675) failed on the earlier indentation defect; the code correction and subsequent catalog/prompt changes do not yet have a confirmed green exact-head run.


### Second exact-head validation findings
- Security run #49356128172 passed both the pinned dependency audit and staging-preflight/AI-approval tests.
- Test run #49356128140 reached the SQLite suite: 134 tests passed and 2 failed. Both failures were stale assertions after the migration/catalog reconciliation: the idempotent migration test still expected migration 0030 as the latest, and the planning-gateway test still expected the older provider model IDs/prices.
- Those assertions were corrected in commits `62072f53ec5c876032651f5a75b7b6e6ef3c34a1` and `3dfbd21cb416e9478707508b41fc1033f84bc54c`. A new exact-head run is required; the failed run did not reach browser, PostgreSQL or Docker stages.

### Remaining AI Workforce product gap
The metered gateway now uses role/mission/instruction-specific trusted prompts and validates the agent spec version. However, the 12 founding agents still share the same broad six-capability grant set and the same `summary + recommendations` output schema. Cross-agent delegation/swarm coordination and division-specific domain tools (finance, CRM, marketing, people, analytics, etc.) are not implemented. The model path is provider-only and disabled; there is no local/open-weight inference runtime yet. Do not present the registry as 12 fully autonomous specialist agents until these controls and tools exist.


## Cross-source audit: Dropbox handoff, roadmap and architecture

Read-only review of the MiFounders Dropbox folder found the latest project handoff at `/MiFounders/04 - Documentation & Roadmap/MiFounders — December 9 Build & Execution Handoff.paper` (modified 2026-12-10), plus the 2026-12-08 roadmap, architecture baseline, project overview and open-source repository audit.

- The December 10 handoff identifies `mifounders/swarm-wave-1` / PR #14 as the active integrated branch and records the same six-tool, metered-worker, credit-lot, browser and staging-gate work. This corroborates selecting PR #14's branch as the current consolidation line.
- The older Project Overview lists 20 specialist roles; the later handoff and current repository use 12 founding agents mapped to 12 divisions. Treat 12 as the current product scope; the 20-role list is an older aspiration, not implemented scope.
- The Dropbox Architecture Baseline and Open-Source Repository Audit select PostgreSQL + FastAPI + Next.js, LangGraph for agent coordination, and Temporal for durable business execution; ERPNext is optional. The current repository has no Next.js manifest, no LangGraph/Temporal dependency or service, and instead uses static HTML/JavaScript served by FastAPI plus a custom database-backed polling worker. This is an explicit architecture divergence to resolve before v1.0; do not blindly add frameworks without a migration plan.
- The December 10 handoff recommends evaluating Railway for persistent PostgreSQL/API/worker hosting and says Vercel team scope was not authorized. The current PR stack does not establish an approved deployment host. Hosting remains undecided; no deployment is authorized.
- Dropbox's v0.9.0-final ZIP and handoff are historical artifacts. The GitHub source import is a 54-text-file reconstruction, not a byte-identical archive; the official binary logo and nested release ZIP/Git bundle were not imported. GitHub confirms `app/static/official-logo.webp` is absent. The current HTML uses a text-based Mi mark.
- PR #1, the import baseline, is still draft/unmerged. PR #14 targets that unmerged import branch. Therefore the safe merge order is PR #1 baseline first, then the validated PR #14 integration branch; do not merge feature stacks directly to main out of order.

### Current integration validation — exact implementation head
- Full run #49356501310 passed on `a95fb17b44d19aecd83215765287b5181dc47f24`: SQLite 136 passed; Chromium/local-SMTP browser regression passed; PostgreSQL 17 136 passed; application/worker Docker build and cleanup passed.
- Security run #49356501238 passed both the pinned dependency audit and staging-preflight/AI-approval tests.
- One upstream Starlette/AnyIO deprecation warning and the GitHub Actions Node 20-to-24 transition warning remain. This validates that exact implementation head only; subsequent documentation-only changes need a fresh exact-head run.


## Wave 1.1 — per-agent capability and idempotency hardening

- All 12 founding specs are now version 1.1.0 with role-scoped grants. Every agent has workflow drafting, model execution (still disabled) and task-context reads. Project reads are granted to 11 roles; People does not receive project or SOP reads. SOP reads are limited to Chief Strategy, Business Architect, Operations, AI Workforce Manager, Automation Engineer and Governance. Task creation is limited to Chief Strategy, Business Architect, Operations, AI Workforce Manager and Automation Engineer, and remains human-approval-gated.
- Migration `0035_agent_capability_matrix.sql` upgrades existing built-in agent instances from spec 1.0.0 to 1.1.0. Custom specs and unrelated agent IDs are untouched. Jobs carrying stale 1.0.0 versions fail closed in both model dispatch and tool execution; resubmit them under the current spec.
- Job idempotency now binds not only payload hash/agent/capability/action but also agent spec version, data scope and requester. Replaying an idempotency key across a spec or permission change is rejected.
- Added tests for version-upgrade migration, role-scoped grant sets, stale-spec rejection, tool execution authorization and idempotency replay boundaries.

### Latest exact-head validation
- Full run #49359454404 passed on `85642c4bc1dfedc9e58cdf7456c7fef1c58be729`: SQLite 143 passed; Chromium/local-SMTP browser regression passed; PostgreSQL 17 143 passed; application/worker Docker build and cleanup passed.
- Security run #49359454379 passed the staging-preflight tests and pinned dependency audit.
- The current agent capability foundation is now role-scoped. Division-specific domain tools, cross-agent delegation/swarm coordination and specialized output schemas remain open.
