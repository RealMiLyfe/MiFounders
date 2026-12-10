# MiFounders Financial Model & Monetization Specification

**Document ID:** MIF- FIN-001  
**Version:** 1.1.0  
**Status:** Approved product direction; FIN-1/FIN-2/FIN-3 and FIN-4 revenue-recognition foundations partially implemented; commercial monetization and release remain gated  
**Applies to:** MiFounders only  
**Baseline:** 2026-12-10  
**Selected payment processor:** Whop (sandbox-first integration; no live connection yet)  
**Related:** `AI_MODEL_GATEWAY.md`, `AI_WORKFORCE_RUNTIME_V1.md`, `WORKER_QUEUE_AND_CONTROLLED_BETA.md`

## 1. Executive decision

The product owner selected the following financial model:

| Dimension | Adopted decision |
| --- | --- |
| Free access | Advertising-supported free entry |
| AI billing | Hybrid: included allowance plus prepaid/paid usage credits |
| Venture monetization | Both service/management fees and separately negotiated ownership or revenue participation |
| Model infrastructure | Hybrid: external model APIs plus self-hosted/open models |

These are product-direction decisions. They do not mean ad serving, payment processing, model-provider calls, equity issuance, or financial transactions are currently implemented or authorized.

**Economic objective:** make MiFounders sustainably self-funding. Each workspace must have cost visibility, each paid entitlement must be bounded, and the platform must not subsidize unlimited high-cost inference.

## 2. Principles and non-negotiable controls

1. **No unlimited inference.** Every model request is subject to a workspace/user budget, plan allowance, concurrency limit, and provider-level hard cap.
2. **No unpriced side effects.** Estimate or reserve cost before dispatch; reconcile actual cost afterward.
3. **Fail closed.** If price metadata, budget state, provider identity, or usage reconciliation is unavailable, deny paid inference or route only to an explicitly authorized zero/low-cost fallback.
4. **No hidden cross-subsidy.** Attribute spend to the requesting workspace, user, venture, agent, workflow, provider, and model where available.
5. **No fake economics.** Revenue, margin, ads, credits, and venture performance must be calculated from posted records, not illustrative estimates.
6. **Separate books.** Platform revenue/costs, customer funds/credits, and each venture's own revenue/costs must be separately identifiable.
7. **Human authorization for financial actions.** Billing, refunds, payouts, ad commitments, and venture capital/equity actions require explicit authorized workflows. Agent approval alone does not initiate a payment.
8. **Privacy and disclosure.** Ads must not be targeted using private prompts, confidential workspace records, model outputs, or sensitive data. Provider data processing and ad disclosures require policy review before launch.
9. **Provider neutrality.** Agent code must request a capability/quality tier; the gateway chooses an approved provider/model from a versioned catalog.
10. **No reliance on token price alone.** Include hosting, GPU utilization, storage, network, retries, moderation, payment fees, support, and idle capacity in unit economics.

## 3. Product monetization

### 3.1 Advertising-supported free tier

Free access is funded partly by advertising, with paid upgrades available. Initial advertising should be contextual and placement-based, not based on private user content.

Requirements:
- Clearly label sponsored placements and distinguish them from agent recommendations and organic results.
- Do not inject ads into agent instructions, model context, or tool outputs.
- Do not sell prompts, model outputs, customer lists, or workspace data.
- Maintain frequency caps, category exclusions, reporting, consent/preference controls, and a user complaint/report path.
- Ads must not block critical workflow, security, billing, or emergency controls.
- Record gross advertiser billings, credits/adjustments, recognized ad revenue, ad-serving costs, and publisher/partner share separately.
- Ads must be disabled for any surface where privacy, policy, or user experience review has not approved them.

Ad serving, advertiser contracts, targeting and billing are not implemented. A constrained FIN-4 accounting service can record an authorized advertising revenue event, publisher payable and tax liability in the authoritative workspace ledger; it does not serve ads or verify impressions. See `MONETIZATION_REVENUE_LEDGER_V1.md`.

### 3.2 Subscriptions and entitlements

Proposed launch tiers for validation (not final prices or current product features):

| Tier | Indicative price | Intended customer | Entitlement direction |
| --- | ---: | --- | --- |
| Free | $0 | Explorer / community user | Ads, basic workspace, tightly capped included usage |
| Founder | $19/month | Individual founder | One primary venture, standard workflows, monthly AI allowance |
| Professional | $49/month | Active operator | Multiple ventures, higher allowance, advanced workflows |
| Business | $149/month | Small team | Seats, team governance, higher allowance, reporting |
| Enterprise | Contract | Larger organization | Contracted capacity, dedicated controls, support and integration scope |

Prices, billing intervals, taxes, refunds, seat definitions, trial policy, and exact allowances require validation before sale. Do not hardcode price strings into entitlement logic.

Subscription system requirements:
- Versioned product/price catalog; subscription and entitlement history.
- Effective-dated plans and grandfathering rules.
- Trial, renewal, cancellation, grace period, delinquency, refund, dispute, and tax states.
- Entitlements checked server-side on every paid capability.
- Plan downgrade must not silently erase user data; it may suspend paid capabilities with clear notice.
- **Whop is the selected payment processor** for checkout, subscriptions, and one-time AI credit purchases. The integration must use server-side checkout creation and verified webhooks; no card data is stored by MiFounders.

### 3.3 Hybrid AI credits

Each subscription includes a defined allowance, measured in cost units rather than a raw shared token count. Customers may purchase additional credits.

Rules:
- Use an internal integer micro-unit (for example, micro-USD) as the canonical cost denomination; never use floating-point arithmetic for balances.
- Show the user a clear estimate or maximum charge before premium/expensive runs where feasible.
- Reserve credits/budget before a model call. Settle the reservation against actual usage and provider price version after completion.
- Release unused reservation; post a compensating adjustment for provider-reported corrections.
- Distinguish promotional credits, subscription-included allowance, purchased credits, and goodwill credits.
- Credits are service entitlements, not bank deposits, cash, securities, or transferable stored value. No cash-out or peer-to-peer transfer in this scope.
- Expire promotional credits only under clearly disclosed terms; do not silently expire purchased balances without legal review and explicit terms.
- Prevent negative balances except a tightly controlled, auditable provider reconciliation adjustment.
- When credits or budget are exhausted, pause paid inference and explain the next step; do not silently charge a payment method.

Credit pricing must include a contribution margin buffer and payment costs. The public rate card must be versioned, visible, and tied to model/provider cost tables. Provider price changes must not retroactively alter already settled usage.

### 3.4 Outcome and service revenue

MiFounders may sell defined deliverables such as a website launch, workflow implementation, business plan, marketing package, or automation setup.

Requirements:
- Each offer has scope, acceptance criteria, exclusions, delivery status, price, tax treatment, refund/cancellation terms, and responsible party.
- Separate platform subscription/usage revenue from service revenue.
- Record third-party contractor/vendor cost and delivery labor/capacity.
- Do not let an agent promise an outcome, delivery date, or legal/financial result outside an approved offer.
- A human must approve scope changes and refunds.

### 3.5 Marketplace revenue

Future marketplace revenue may include listing fees, transaction commissions, or revenue share on approved workflow packs, templates, integrations, and professional services.

Requirements:
- Track gross transaction value, platform commission, taxes, refunds, chargebacks, provider/publisher payable, and net platform revenue separately.
- Publish fee schedule and seller terms before enabling transactions.
- Maintain seller identity, payout, tax, dispute, refund, and prohibited-item controls.
- No marketplace transaction or payout execution is enabled by this document.

### 3.6 Venture monetization: fees and participation

Both approaches are adopted, but each venture agreement must choose and define its actual commercial arrangement.

**Fee-based arrangements:** fixed setup fee, milestone fee, recurring management fee, or performance fee with a precise calculation and measurement period.

**Ownership/revenue participation:** only through a separately negotiated, signed agreement defining entity, percentage or formula, vesting/earning conditions, contributions, governance, dilution, duration, termination, buyout, tax/accounting, IP ownership, and dispute handling.

Guardrails:
- Never infer equity or ownership from use of the platform, a subscription, an AI contribution, or an informal conversation.
- Do not issue, promise, tokenize, custody, trade, or value securities/equity through the product without qualified legal and compliance review.
- Record venture-level finances separately from platform finances.
- Platform management fees and venture distributions must be invoiced/posted distinctly.
- Related-party transactions require disclosure and independent approval.
- An AI agent may draft an agreement or financial scenario but cannot execute, sign, transfer funds, or alter ownership records.

## 4. Model infrastructure and gateway

### 4.1 Provider topology

All model calls pass through one server-side Model Gateway. Agents do not call providers directly and never receive provider API keys.

Gateway responsibilities:
- Approved provider/model catalog with versioned input/output prices, context limits, capabilities, region, data policy, and availability.
- Routing by task class, quality tier, latency target, data classification, and budget.
- API providers for elastic capacity and high-quality tasks.
- Self-hosted/open models for suitable high-volume, predictable, privacy-sensitive, or cost-sensitive workloads after GPU/TCO validation.
- Circuit breakers, timeout ceilings, concurrency limits, retry policy, provider health, and operator kill switch.
- Prompt/data minimization, redaction policy, request IDs, usage capture, and safe error handling.
- No arbitrary model-selected endpoint, provider, tool, or model name from user input.

### 4.2 Routing policy

Default strategy:
- Deterministic code first when the task does not require a model.
- Small/low-cost model for classification, extraction, formatting, and simple drafting.
- Mid-tier model for routine planning and analysis.
- Advanced model only for tasks whose quality requirement justifies the incremental cost.
- Self-hosted model only when measured total cost per successful task, reliability, quality, and operations are better than API alternatives.
- Escalation to a more expensive tier requires a reason code and remaining budget.
- Multi-agent parallelism is opt-in per workflow and bounded by fan-out, tokens, wall-clock time, and aggregate spend.

### 4.3 Cost calculation

For each request, calculate:
- Input token cost = input tokens × effective input price.
- Output token cost = output tokens × effective output price.
- Add cached token, image/audio/video, tool, hosting/GPU, and other provider-specific charges where applicable.
- Convert to integer micro-USD using a documented rounding rule.
- Store provider price-list version and effective timestamp.
- Track estimated cost, reserved amount, actual provider cost, and settled amount separately.

Self-hosted cost allocation must include GPU/CPU instance time, idle capacity, memory, storage, network, power where known, orchestration, model download/cache, maintenance, and failed jobs. Do not label self-hosted inference free.

### 4.4 Existing code baseline (2026-12-10)

The development branch now has an optional LiteLLM-compatible server-side planning gateway, disabled by default. The code includes a nine-alias model catalog spanning OpenAI, Anthropic, and Google; versioned reference prices; per-request input/output caps; platform and workspace budget reservations; a one-time dispatch claim; prepaid AI-credit reservation before dispatch, exact usage capture and unused-credit release; held credits and budgets for uncertain outcomes; normalized provider usage settlement; cached-input pricing; and exact micro-USD usage with cumulative rounded-cent provider-expense postings to the double-entry ledger. The checked-in LiteLLM config is an example only; provider keys belong in a separate secret manager, and all catalog models remain disabled until an operator enables them.

This is not yet general task-class routing across all agents, a multi-provider failover policy, or a production LiteLLM deployment. The gateway currently selects one approved alias per deployment configuration. Open-weight serving with vLLM/SGLang remains an evaluation roadmap item, not a running production service. No real provider request has been verified from the current environment.

Whop sandbox checkout/webhook foundations, subscriptions/entitlements, payment/refund postings, and operator-driven payout-to-workspace allocation are also present in the development branch. AI-credit balances can be granted and refunded. Migration 0026 and the FIN-3 credit meter now reserve the conservative estimated provider cost before dispatch, capture exact settled micro-USD, release the unused reservation, and hold credits when provider outcomes are uncertain. One credit unit is one micro-USD. The gateway requires an available prepaid credit balance before a model call; subscription-included allowance issuance and live provider settlement remain gated. Keep provider and payment integrations disabled until provider terms, data policy, pricing, monitoring, credentials, and security gates are approved.

## 5. Cost-control policy

### 5.1 Budget hierarchy

Every request must satisfy all applicable limits:
- Platform-wide daily/monthly provider spend ceiling.
- Provider-specific daily/monthly ceiling.
- Workspace daily/monthly spend cap.
- User daily/monthly cap.
- Venture/project budget where applicable.
- Agent/workflow run budget.
- Per-request maximum estimated cost.
- Per-request input/output token cap.
- Concurrent request and queue-depth cap.
- Timeouts and bounded retry/fan-out count.

The effective budget is the strictest remaining limit in the hierarchy.

### 5.2 Reserve / execute / settle

1. Authenticate and authorize user/workspace/agent/capability.
2. Resolve entitlement and remaining allowance/credits.
3. Estimate worst-case cost from model, token caps, and price version.
4. Atomically reserve budget/credits using a unique request/idempotency key.
5. Dispatch only if all reservations succeed.
6. Capture provider usage and price version; if usage is absent, mark cost as estimated/unreconciled and apply a conservative configured charge or suspend further premium use pending reconciliation.
7. Settle actual cost; release unused reservation; record any difference.
8. Emit immutable-in-application audit events and financial ledger postings.
9. Expose cost and usage to authorized customer and operator dashboards.

A retry must reuse a safe idempotency identity where supported and must never create duplicate credit charges. Provider retry after an ambiguous timeout must be treated as potentially billable.

### 5.3 Circuit breakers and abuse

- Kill switch by platform, provider, model, workspace, and capability.
- Disable expensive tier when provider pricing is missing or stale.
- Deny request when reservation cannot be recorded.
- Rate-limit user, workspace, IP, API key, and agent.
- Detect recursive agent loops, repeated tool/model cycles, abnormal fan-out, and sudden spend spikes.
- Alert at configurable thresholds (recommended starting thresholds: 50%, 75%, 90%, 100% of budget).
- At 100%, pause paid inference unless an explicitly authorized overage contract applies.
- No auto top-up or automatic charge without clear user opt-in and a defined cap.

## 6. Financial accounting and data model

Use PostgreSQL as the production source of truth. Monetary values are integer minor units for currency amounts and integer micro-USD for internal inference cost. Store currency code on every monetary record. Do not use binary floating point for money.

### 6.1 Required ledgers

**Double-entry general ledger**
- accounts: chart-of-accounts code, account type, currency, status.
- journal_entries: source type/id, effective date, posted date, status, idempotency key, actor, memo.
- journal_lines: account, debit, credit, currency, workspace/venture/cost-center dimensions.
- Every posted journal entry must balance per currency.
- Posted entries are immutable; corrections use reversing and replacement entries.

**AI usage cost ledger**
- model_requests: request ID, workspace/user/venture/agent/workflow, provider/model, price version, task class, data class, status, token counts, estimated/reserved/actual micro-USD, timestamps, idempotency key.
- provider_price_versions: provider/model, modality, input/output/cached prices, currency, effective_from/to, source and approval.
- usage_settlements: provider usage receipt/reference, reconciliation status, settled cost, adjustments.

**Credits and entitlements**
- credit_accounts: owner/workspace, currency denomination, status.
- credit_lots: source (included/purchased/promotional/goodwill), original amount, remaining amount, expiry, restrictions, purchase/payment reference.
- credit_ledger: append-only grant, reserve, capture, release, refund, expire, adjustment events.
- reservations: request key, reserved units, captured units, released units, state.
- entitlement_periods: plan, included allowance, period start/end, status, source subscription.

**Subscriptions and billing**
- product_catalog, price_versions, subscriptions, subscription_items, invoices, invoice_lines, payments, refunds, disputes, tax_records, processor_events.
- Store processor event IDs and idempotency keys; verify signatures and replay safely.
- Never store full card numbers or security codes.

**Ads**
- ad_campaigns, ad_placements, impressions, clicks, advertiser_invoices, adjustments, partner_payables, consent/preferences, fraud/invalid-traffic signals.
- Avoid storing or exposing private prompts or confidential workspace content for targeting.

**Venture and service accounting**
- ventures, venture_memberships/agreements (access-controlled), service_offers, service_orders, milestones, invoices, expenses, vendor_payables, revenue_share_calculations, distributions.
- Equity/ownership agreements and cap-table data require separate access controls and legal review; do not conflate ownership percentages with cash revenue.

### 6.2 Suggested posting examples

Illustrative only; exact account mapping and revenue recognition must be reviewed by an accountant.

- Subscription invoice: debit accounts receivable; credit deferred subscription revenue (or revenue as earned, according to policy).
- Cash receipt: debit cash/processor clearing; credit accounts receivable.
- Model provider invoice: debit AI inference expense; credit accounts payable.
- Paid credit sale: debit cash/processor clearing; credit deferred credit liability/contract liability until credits are consumed or recognized under the approved accounting policy.
- Credit consumption: debit deferred credit liability; credit AI/usage revenue, with a corresponding AI inference expense posting.
- Ad revenue: debit receivable/clearing; credit advertising revenue as the applicable impression/click/contract performance obligation is satisfied.
- Venture management fee: separate platform service revenue and venture expense/payable.
- Equity investment or ownership interest: separate legal entity and accounting treatment; never post as subscription or AI revenue.

Accounting policy, revenue recognition, taxes, stored-value treatment, and equity accounting require a qualified accountant and legal counsel before production billing.

### 6.3 Reconciliation

Daily automated reconciliation should compare:
- Payment processor settlements against invoices, refunds, disputes, fees, and cash clearing.
- Provider usage exports/invoices against model_requests and usage_settlements.
- Credit lot balances against append-only credit events.
- General ledger trial balance and subsidiary ledgers.
- Ad network reports against impressions/clicks and receivables.
- Venture books against source invoices, bank feeds, and approved agreements.

Mismatches create visible exceptions, not silent balancing adjustments. Corrections require actor, reason, source evidence, approval, and reversing entry.

## 7. Reporting and unit economics

Required dashboards:
- Platform MRR/ARR, recurring revenue, service revenue, marketplace revenue, ad revenue, refunds, and net revenue.
- AI cost by provider/model/workspace/user/agent/division/venture/task.
- Revenue less inference and infrastructure cost; gross margin by plan, workflow, and customer cohort.
- Credit issuance, usage, outstanding liability, expirations, refunds, and breakage policy status.
- Provider mix, model success rate, latency, retries, cache hit rate, and cost per successful task.
- Ad fill, viewability/valid impressions, effective CPM, revenue, and partner share.
- Venture-level P&L, cash flow, fee income, expenses, and separately reported ownership interests/distributions.
- Forecast vs actual, budget burn, concentration risk, and delinquent receivables.

Do not report gross merchandise value, customer funds, credit sales, venture revenue, or investment value as platform revenue.

## 8. API and service boundaries

Proposed internal services (names illustrative):
- `ModelGateway`: route, estimate, reserve, dispatch, settle, and record model usage.
- `CostPolicyService`: hierarchical budgets, per-request caps, kill switches, alerts.
- `EntitlementService`: plans, included allowance, feature/seat limits.
- `CreditLedgerService`: grants, reservations, capture, release, refund, adjustments.
- `BillingService`: subscription lifecycle, invoice records, processor webhooks, refunds/disputes.
- `AdAccountingService`: placement, impression/click accounting, advertiser billing.
- `VentureAccountingService`: venture cost centers, service orders, fee and participation records.
- `GeneralLedgerService`: journal posting, reversal, close, reconciliation, reporting.

All writes require authenticated service identity, workspace/venture scope, idempotency key, and audit event. Service-to-service authentication must be explicit. No agent may write directly to ledger tables.

Proposed API surface:
- `GET /api/billing/entitlements`
- `GET /api/ai/usage`
- `GET /api/ai/budget`
- `POST /api/ai/credits/checkout-intent` (creates a processor intent only after payment integration is approved; never marks paid by itself)
- `GET /api/ai/credits/ledger`
- `GET /api/finance/summary`
- `GET /api/finance/ledger` (authorized finance roles only)
- `POST /api/admin/model-prices` (privileged, reviewed, versioned price catalog update)
- `POST /api/admin/budgets` (privileged budget policy update)

Webhook endpoints must verify provider signatures, reject replay, persist the raw event reference safely, and process idempotently. These are specifications, not existing routes.

## 9. Permissions and governance

- Workspace owner/admin manages plan and workspace budgets; finance role may view approved finance reports; ordinary members see only their own usage and authorized workspace summaries.
- Only designated billing administrators can initiate subscription changes/refunds.
- Only designated finance operators can post/reverse journals or approve reconciliations.
- Provider/model price changes require dual control (proposer and reviewer differ).
- Agents may propose budgets, pricing, invoices, or venture scenarios, but cannot approve or post them.
- Customer and venture records must enforce tenant isolation and row-level access checks at every API boundary.
- Financial audit events must not include full payment credentials, API keys, raw prompts, or sensitive personal data.

## 10. Implementation roadmap and acceptance gates

### FIN-1 — Financial foundation
- Add migrations for currency-safe ledger primitives, dimensions, idempotency, and append-only events.
- Implement balanced double-entry journal posting and reversal.
- Add tests for concurrent postings, duplicate webhook replay, currency mismatch, tenant isolation, and ledger immutability.
- Acceptance: every posted journal balances; duplicate source events do not duplicate postings; no cross-workspace reads/writes.

### FIN-2 — Model cost metering
- Extend the existing disabled gateway with provider/model catalog, versioned prices, request IDs, token/usage capture, estimated/reserved/actual costs, and provider reconciliation.
- Add per-request, user, workspace, venture, provider, and platform budgets plus kill switches.
- Acceptance: missing price/usage fails safely; reservation is atomic; retries cannot double-charge; cost dashboards reconcile to provider evidence.

### FIN-3 — Entitlements and credits
- Build plans, subscription entitlement periods, included allowances, credit lots, append-only credit ledger, reserve/capture/release/refund, and customer usage display.
- Integrate one payment processor only after business, tax, legal, and security review.
- Acceptance: processor webhooks are signature-verified and idempotent; no card data stored; no negative credit balances; paid usage cannot exceed authorized budget.

### FIN-4 — Subscriptions and billing
- Implement checkout/customer portal adapter, invoice state, cancellations, refunds, tax records, delinquency/grace handling, and finance reconciliation.
- Acceptance: sandbox payment tests, refund/dispute tests, reconciliation, audit, and clear customer billing UX.

### FIN-5 — Advertising
- Select ad-serving partner or implement direct-sold inventory only after privacy and legal review.
- Add placement/consent/frequency controls, ad labeling, impression/click validation, advertiser invoicing and revenue reports.
- Acceptance: no private-content targeting; ads are clearly identified; user preferences work; fraud/invalid traffic and revenue reconciliation tested.

### FIN-6 — Services, marketplace, and venture economics
- Add service catalog/orders/milestones, seller/partner commission records, venture cost centers, management-fee billing, and agreement-controlled participation calculations.
- Acceptance: contracts define terms; all fees are disclosed; venture and platform books remain separate; payouts and ownership changes require human legal/finance approval.

### FIN-7 — Financial operations and beta gate
- Add close/reconciliation workflow, finance roles, reports, budget alerts, backup/restore, audit export, incident and refund procedures.
- Acceptance: accountant-reviewed chart of accounts/revenue policy; legal review of credits, ads, marketplace, and venture participation; security review; full staging and processor sandbox drills; no critical/high unresolved issues.

No payment processor, ad network, real model provider, cash movement, equity/cap-table operation, or public billing should be enabled until the relevant acceptance gate is passed and separately authorized.

## 11. Proposed initial operating limits

Initial limits must be configured, measured, and revised from staging evidence. They are conservative starting policy proposals, not existing settings:
- Free: low daily request cap, low per-request cost cap, no expensive model tier by default.
- Founder: included monthly allowance plus opt-in top-ups; strict daily ceiling.
- Professional: higher allowance and workspace budget, still with per-run cap.
- Business: admin-controlled team budget and member-level sublimits.
- Enterprise: negotiated hard cap, invoice terms, and explicit overage policy.
- Platform: global daily and monthly spend ceiling; provider-specific caps; alert at 50/75/90/100 percent.
- Self-hosted: no GPU fleet purchase until measured utilization and break-even analysis justify it.

The exact dollar amounts and credits per plan are intentionally TBD until provider price sheets, expected workload, payment fees, and support costs are measured.

## 12. Open decisions before implementation

1. Legal entity and jurisdiction for subscriptions, ads, services, marketplace, and venture agreements.
2. Accountant-approved chart of accounts, tax treatment, deferred revenue/credit accounting, and revenue recognition.
3. Payment processor and supported countries/currencies.
4. Provider list, price feed, data residency/retention terms, and self-hosted deployment economics.
5. Final plan prices, allowance amounts, top-up bundles, expiry/refund policy, and overage terms.
6. Ad partner vs direct-sold inventory, placement policy, and privacy/consent design.
7. Venture contract templates, valuation, ownership governance, and conflicts/related-party rules.
8. Finance role matrix, reconciliation owner, monthly close owner, and support/refund operator.

## 13. Current status and release boundary (2026-12-10)

**Adopted:** ads-supported free entry; hybrid AI allowances and prepaid credits; service fees plus separately negotiated venture participation; hybrid hosted/open-weight model infrastructure; Whop as the selected checkout processor.

**Implemented in the development branch, automated tests pending at the latest payout-allocation commit:** FIN-1 double-entry ledger, append-only hash-chained audit events and reversals; FIN-2 budget reservation, dispatch protection, LiteLLM-compatible usage settlement, cached-input pricing and provider expense postings; nine disabled provider catalog aliases across OpenAI, Anthropic and Google; Whop sandbox checkout adapter, signed webhook inbox/deduplication, payment/refund/membership/dispute processing, payout fee/net capture, bank-evidence matching, and operator-driven payout allocation to source workspace payment orders with balanced immutable cash/clearing/fee journals; Financial Command dashboard/API includes allocated payout fees.

**Partially implemented:** subscription checkout/entitlement lifecycle and AI-credit purchase grants/refund reversals. FIN-3 now has prepaid credit reserve/capture/release and held-outcome handling in the metered gateway, plus an authenticated user balance endpoint. Credit bundle values are configured as integer micro-USD units; subscription-included allowance issuance, expiry/lot accounting, credit corrections and live provider settlement remain gated. Payout reversal accounting and automated bank-statement ingestion are also not implemented.

**Still gated or unimplemented:** live Whop sandbox checkout/webhook and real withdrawal drills; real provider calls and private LiteLLM deployment; automatic multi-provider task routing/failover; vLLM/SGLang deployment and open-weight model evaluation; AI credit consumption and included allowance issuance; ad serving and advertiser accounting; marketplace commissions; venture fee/participation agreements and venture accounting; accountant/legal review, independent security review, staging operations and beta support controls.

**Release gate:** keep provider calls disabled, Whop production checkout locked, and ads/venture/marketplace financial actions unavailable until the corresponding FIN milestone, security review, legal/accounting review, real staging tests, and explicit operator authorization are complete.


## 14. Payment processor decision — Whop

Whop remains the selected processor for MiFounders checkout, recurring subscriptions, one-time AI-credit purchases, and service checkout. The branch contains a sandbox-only checkout adapter, server-created checkout configurations, signed webhook verification via the official SDK, idempotent event inbox, payment/refund/dispute/membership processing, and a payout register. Bank matching requires finance-operator evidence. Workspace payout allocation requires the finance-admin key plus the configured accountable operator user ID; allocations must identify source orders and are posted as immutable double-entry journals. Production checkout remains explicitly blocked.

No sandbox API key, webhook secret, account ID, plan IDs, or public staging URL is configured in the repository, so no live sandbox checkout, webhook delivery, withdrawal or bank reconciliation has been performed. No production money movement has occurred. See 'WHOP_SANDBOX_BILLING.md' for current implementation, operator API, configuration, and acceptance gates.

Official references: https://docs.whop.com/developer/quickstart, https://docs.whop.com/developer/guides/webhooks, and https://docs.whop.com/api-reference/withdrawals/retrieve-withdrawal.
\n\n## 12. FIN-4 implementation increment\n\nThe current working branch adds migration 0029 and `app/revenue_ledger.py`. It recognizes four source classes (advertising, marketplace commission, venture management fee, and venture participation share) with integer cents, exact gross allocation across platform revenue/partner payable/tax, immutable idempotency, same-workspace venture checks, and balanced FIN-1 journal entries. Owner/admin APIs expose event creation/listing and dashboard source totals. This is accounting infrastructure only; it does not activate ads, marketplace checkout, seller payouts, advertiser billing, or equity. See `MONETIZATION_REVENUE_LEDGER_V1.md`.\n