# Arena API provider assessment

**Status:** Compatibility verified from Arena's current API documentation; MiFounders integration remains disabled and is not yet live-tested. No Arena key is stored in this repository.

## Decision

Use Arena as the upstream model supplier behind the existing MiFounders metered gateway and a private LiteLLM Proxy. Keep MiFounders FIN-2, FIN-3, and the double-entry ledger authoritative.

Arena accepts OpenAI-compatible requests at `https://api.arena.ai/v1`, including `POST /v1/chat/completions` and `GET /v1/models`, with a bearer API key. It also supports an Anthropic-compatible Messages API. This is sufficient protocol compatibility for a LiteLLM upstream adapter, but it does not by itself prove that the current MiFounders catalog, prices, or dispatch adapter are configured for Arena.

## Integration shape

```text
MiFounders agent / planning gateway
  -> FIN-2 budget reservation + FIN-3 credit reservation
  -> private LiteLLM Proxy (stable MiFounders aliases)
  -> Arena OpenAI-compatible API
  -> selected direct model ID
  -> normalized usage back to MiFounders
  -> FIN-2 settlement + FIN-1 expense posting
```

- Keep the MiFounders request and job idempotency controls. Never dispatch before both budget and credit reservations commit.
- Configure Arena credentials only in the LiteLLM secret store. MiFounders API/worker containers should hold only a scoped LiteLLM virtual key.
- Map each MiFounders alias to one explicitly selected Arena direct model ID. Verify the actual IDs against the authenticated `GET /v1/models` response before enabling.
- Do not use `arena-auto` for billable MiFounders execution yet. Arena documents that the router may choose the serving model and its response identifies `arena-router`, not the actual model. MiFounders currently needs a deterministic, effective-dated price version to settle each request accurately. Router pricing could be supported later only after a documented, auditable rate schedule and usage receipt are validated.
- Do not enable multimodal, cache-write, tool-call, or long-context pricing paths until MiFounders can reserve and settle every billable component. Keep the existing fail-closed behavior for unknown usage.
- Arena's API reports usage and has a usage dashboard. MiFounders must still reconcile the upstream receipt and usage against its own FIN-2 record; Arena's dashboard is not a substitute for the MiFounders ledger.

## Cost and data-processing gates

Arena's documentation describes usage-based charges against the Arena workspace balance. Direct models require paid or eligible promotional funds; the router has its own prices. Arena's Terms describe prepaid balances as non-refundable except as stated or required by law, expiring one year after purchase, and permit auto-recharge if enabled. Do not enable auto-recharge.

Arena's current Terms also grant Arena rights to process Customer Content for service operation, improvement, security and feature development, including model training; inputs may be sublicensed to model providers and service providers. Model providers process inputs under their own terms. Arena says content deletion may be requested after termination, subject to stated exceptions. This is a material privacy review gate: do not send MiFounders end-user confidential, personal, regulated, or sensitive workspace data until contractual terms, provider/model terms, notices/consents, data minimization, and an appropriate privacy/security review are completed. Arena's Terms prohibit submitting certain restricted categories absent a separate agreement.

## Current implementation limits

- MiFounders' current gateway is designed around stable LiteLLM aliases, MiFounders catalog IDs, and MiFounders effective-dated prices.
- The existing nine catalog entries are not automatically Arena model IDs. Do not replace model names or prices by guesswork.
- A working Arena API key and the account's authenticated model list are needed to validate accessible model IDs and exact account eligibility. Do not paste the key into GitHub or chat; provision it directly into the deployment secret manager / LiteLLM secret store when the provider is explicitly re-enabled.
- No live provider call, credit purchase, auto-recharge, or paid model activation is authorized by this assessment. Paid provider activation remains disabled until the founder explicitly resumes it.

## Official references

- Arena API format, endpoints, authentication, model listing, router behavior and rate limits: https://platform.arena.ai/docs/api
- Arena API pricing and usage: https://help.arena.ai/articles/7012906717-arena-api-api-pricing-and-credit-usage
- Arena API model availability: https://help.arena.ai/articles/7892176693-arena-api-available-models-and-capabilities
- Arena API Terms (December 16, 2026), especially Sections 1.2–1.4, 2.3, 3.2–3.3, 4.1–4.4 and 5.3–5.8: https://platform.arena.ai/terms
