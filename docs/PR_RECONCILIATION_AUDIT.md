# PR 1–15 overlap and migration reconciliation audit

**Audit scope:** pull requests #1 through #15 in `RealMiLyfe/MiFounders`.  
**Reconciliation target:** `mifounders/swarm-wave-1`, with reviewable follow-up changes on `mifounders/phase1-stabilization`.  
**Safety:** no PR was merged, no deployment or beta was started, and no paid provider or Arena AI execution was enabled.

## Executive decision

Treat PR #14 as the consolidated implementation candidate. It is based on the imported v0.9.0-dev source and contains the current integrated application plus migrations 0013–0038. Do not merge the older feature branches wholesale: several use migration numbers already occupied by different migrations in the PR #2 lineage, and several contain older snapshots of files now evolved in #14.

The only confirmed code-level gap worth carrying forward from the later branches is PR #6's stronger staging preflight validation. That validation has been reconciled into this branch while preserving PR #14's existing invite-only, verified-email, SMTP, Whop sandbox, and AI staging approval gates. PR #13's two apparently unique lines are not a missing behavior: PR #14 already waits on the same authoritative membership API predicate.

## Pull request disposition

| PR | Work | Audit finding | Reconciliation decision |
|---|---|---|---|
| #1 | Import MiFounders v0.9.0-dev baseline | Foundational application, migrations 0001–0012, tests, docs, Docker and CI baseline. | Keep as the source-import lineage; do not re-import. |
| #2 | Persistent AI Workforce runtime, tools, finance and Whop | Major runtime foundation. Its later migration numbers collide with subsequent feature branches. PR #14 contains the evolved runtime, finance, Whop and model-catalog work. | Do not merge #2 wholesale; use #14 as the integration candidate. |
| #3 | Temporary metered-gateway CI validation | Temporary branch repeating a subset of #2's files and migrations. Closed, not merged. | No unique product work to recover. |
| #4 | Temporary Whop withdrawal fee validation | Full-tree snapshot based on the older runtime lineage; repeats #1/#2 source and migrations. Closed, not merged. | No separate merge. |
| #5 | Temporary Whop fee-type correction | Duplicate validation snapshot of the same full-tree implementation. Closed, not merged. | No separate merge. |
| #6 | Harden staging preflight and AI release gates | Adds stricter DSN, secret entropy, HTTPS-origin, worker-ID and model-gateway checks. PR #14 had the earlier preflight but not these stronger checks. | Ported the hardening into this branch; retained all #14 staging, SMTP, invitation and AI approval checks. Added regression tests. |
| #7 | Expiring AI credit lots and subscription allowances | Credit-lot lifecycle is present in #14 in a newer schema/API shape. PR #14's application also contains subscription allowance grant/reversal paths. PR #7's migration and tests target its older schema. | Do not copy its migration or source file. Keep #14's schema and implementation. Adapted three additional #7 test scenarios to the #14 schema: grant idempotency/conflicting replay, earliest-expiry-first allocation with source-lot restoration, and insufficient-credit atomicity. The old #7 migration fixture and old column layout were not copied. |
| #8 | FIN-4 revenue ledger v2 | Closed branch repeats the credit-lot migration and adds revenue recognition. Its 0028/0029 sequence conflicts with the existing model-catalog lineage. | Superseded by #10/#14; no merge. |
| #9 | Worker liveness / operational health v1 | Closed branch adds worker heartbeat migration 0030, which collides with the existing provider-price migration lineage. | Superseded by #11/#14; no merge. |
| #10 | FIN-4 revenue recognition v3 | Revenue migration is byte-for-byte identical to PR #14's migration 0032. Application code differs in the settlement-clearing account: #10 uses 1010 (Whop processor clearing), while #14 uses 1020 (monetization settlement clearing). | Keep #14's 1020 mapping; it separates monetization settlement clearing from Whop processor clearing. Do not overwrite with #10. |
| #11 | Worker liveness / operational health v2 | Heartbeat functionality is present in #14 as migration 0031 and evolved worker/runtime code. #14 includes lease renewal behavior as well. | Do not merge the older worker implementation. |
| #12 | Long-running worker lease heartbeat | Its `tests/test_worker_lease_heartbeat.py` is byte-for-byte identical to the file already in #14. The worker code is also present in #14 in the evolved implementation. | Already included; no cherry-pick. |
| #13 | Account-flow hardening and browser regression | Browser/account flow changes are present in #14. The two extra membership assertions are logically covered by #14's `member_absent_from_api()` wait predicate against the same authoritative API. | No additional code copied; avoid duplicate browser assertions. |
| #14 | Metered model execution in approved AI Workforce | Current integrated candidate: delegation, metered gateway, credits, ledger, Whop, worker health/lease, retention, governance, staging controls and migrations 0013–0038. | Primary integration branch; continue validating here and through stacked PRs. |
| #15 | Stabilization and no-duplicate roadmap | Corrects a hard-coded migration-count assertion and documents remaining completion work. | Retain as the reviewable stabilization branch; this audit and PR #6 hardening are added here. |

## Migration collision map

The older branches reused migration prefixes that were already occupied by the #2 model-catalog lineage. Do not cherry-pick those files under their old names and do not edit already-applied migrations to make the histories appear aligned.

| Concern | Older branch migration | Existing #2 lineage / PR #14 mapping | Decision |
|---|---|---|---|
| Anthropic model aliases | #2: 0028 | #14: 0028 | Keep the #14 model-alias migration. |
| Credit lots / allowances | #7: 0028; #8 repeats 0028 | #14: 0030 | Keep #14's evolved 0030 schema. |
| Provider catalog refresh | #2: 0029 | #14: 0033 | Keep #14's catalog migration at 0033. |
| Revenue events | #10: 0029; #8 also introduced 0029 | #14: 0032 | The revenue SQL is identical; keep the single #14 copy at 0032. |
| OpenAI standard price correction | #2: 0030 | #14: 0034 | Keep #14's price correction at 0034. |
| Worker heartbeats | #9/#11: 0030 | #14: 0031 | Keep the #14 heartbeat migration at 0031. |
| Agent model output records | Not in the older #2 prefix sequence | #14: 0029 | Keep the #14 migration at 0029. |
| Capability matrix / delegation | Later integrated work | #14: 0035–0036 | Keep the #14 migrations. |
| Retention lease / workspace holds | Later integrated work | #14: 0037–0038 | Keep the #14 migrations. |

The resulting #14 migration sequence is the authoritative candidate sequence: 0001–0038, with one ordered migration per version. The stabilization readiness test now compares against the registered migration list instead of a hard-coded count.

## Verified overlap details

- PR #7's old credit-lot schema uses `source_type/source_id`, allocation ordering and event uniqueness by workspace/user. PR #14's 0030 schema has a newer idempotency-key-based lot model, order and period references, status tracking, and different reservation-allocation columns. These are not safe file-level substitutions.
- PR #14's `app/main.py` includes subscription allowance grant handling and allowance reversal paths, and `app/ai_credit_meter.py` includes expiry, purchase reversal and subscription allowance revocation. The older #7 implementation must not be layered on top.
- PR #10's revenue-event migration is exactly the same SQL as #14's 0032. Its only observed application-code difference is the clearing account selection; #14's 1020 monetization clearing account is retained.
- PR #12's lease-heartbeat test file is an exact content match with #14.
- PR #13's additional membership-removal check is already expressed in #14's wait predicate, which polls the same membership API until the removed member is absent.
- PR #6's stronger staging checks were missing from #14. The merged implementation now validates complete PostgreSQL credentials, rejects local/placeholder database hosts, checks secret entropy and whitespace, rejects placeholder/non-origin public URLs, validates worker ID format, and requires a private HTTPS LiteLLM endpoint, a scoped key, provider/privacy review, data notice and configured budgets when AI is enabled. It also retains #14's explicit staging AI approval, invite-only admission, verified-email, SMTP and Whop sandbox gates.

## Safe reconciliation rules

1. Keep PR #14 as the integration base and PR #15 as the reviewable stabilization branch.
2. Do not merge PR #2, #6, #7, #10, #11, #12 or #13 as whole PRs into #14. Their overlapping work is either already present or has been reconciled selectively.
3. Do not cherry-pick migration files from #7–#11 under their original numbers. Any genuinely new schema change must receive a new forward-only migration after 0038, with SQLite and PostgreSQL coverage.
4. Keep PR #3–#5, #8 and #9 closed as temporary or superseded branches.
5. Keep the remaining superseded open PRs available for review until the owner approves closing them. No branch has been deleted.
6. Re-run the complete CI matrix on the updated #15 head. A passing result is not claimed until GitHub reports the exact head commit green.
7. Keep paid model dispatch, Arena AI execution, live payment movement, production deployment and controlled beta disabled pending their separate approval gates.

## Remaining verification

- Exact-head GitHub Actions: SQLite, browser regression, PostgreSQL integration, Compose validation and Docker build.
- Verify the expanded credit-lot suite against the current #14 schema, including idempotent grants, FIFO expiry allocation, insufficient-credit atomicity, capture/release, expiry, refund reversal and allowance revocation.
- Re-run staging preflight regression tests and review the redacted deployment configuration.
- Continue end-to-end approval → dispatch → metering → settlement → ledger reconciliation tests.
- Reconcile PR history and close superseded open PRs only after review approval.
