# MiFounders — token efficiency and open-weight model roadmap

**Decision:** keep LiteLLM as the one gateway and the FIN-2 meter/FIN-1 ledger authoritative. Optimize by avoiding repeated context first, retrieving only relevant context second, and evaluating lossy compression last. Do not reduce token counts at the expense of answer quality or tool correctness.

## Selected free/open-source components

| Component | GitHub | License / role | MiFounders decision |
|---|---|---|---|
| LiteLLM | https://github.com/BerriAI/litellm | MIT; unified proxy, routing, budget controls, provider cache usage normalization | Already selected and integrated as the gateway; FIN-2 remains authoritative for reservations and settlement. |
| Qdrant | https://github.com/qdrant/qdrant | Apache-2.0; production vector search, metadata filters, hybrid dense/sparse retrieval, multitenancy | Recommended for a later RAG/context retrieval phase if Postgres/pgvector is insufficient. Retrieval reduces prompt size without rewriting the source text. |
| LLMLingua / LLMLingua-2 | https://github.com/microsoft/LLMLingua | MIT; prompt compression research/implementation | Benchmark-only. Do not place in the default production path. The package advertises alpha development status and compression is lossy; preserve original evidence and compare output quality before considering opt-in use. |
| Mem0 | https://github.com/mem0ai/mem0 | Apache-2.0; agent memory layer | Evaluate against the existing MiFounders memory/context services before adoption. Do not introduce a second memory source until data ownership, tenant isolation, retention, deletion, and audit semantics are mapped. |
| vLLM | https://github.com/vllm-project/vllm | Apache-2.0; high-throughput open-weight model serving | Primary self-hosted inference candidate. Exposes an OpenAI-compatible server that LiteLLM can route to. |
| SGLang | https://github.com/sgl-project/sglang | Apache-2.0; high-performance serving and structured generation | Benchmark alternative to vLLM on the same model/hardware; select one production runtime based on quality, throughput, cost, and operations. |

The repositories are free to use under their listed licenses; GPU hardware, hosting, power, storage, model downloads, and operational support are not free.

## Token savings without quality loss

### 1. Provider-native prompt caching — first choice

- Keep stable system/agent instructions and tool schemas at the beginning of prompts.
- Keep request-specific user data after the stable prefix.
- Avoid injecting timestamps, random IDs, or changing metadata into the cacheable prefix.
- Use provider-native prompt caching where available; it reuses exact context rather than deleting information.
- FIN-2 now records cached input tokens and applies the model's configured cached-input price from the exact price version. Reservations still cover the conservative uncached input cap.
- Cache-write tokens are not priced yet; a response containing unpriced cache writes is held for reconciliation rather than underbilled.

This is the safest first optimization. Cache thresholds, TTLs, eligibility and hit rates vary by provider/model, so verify them with real staging requests before projecting savings.

### 2. Retrieval before generation — second choice

Use Qdrant only when MiFounders' existing Postgres search is not sufficient. Store source references and tenant/venture metadata; retrieve the smallest relevant set of passages for each task. Keep original source records unchanged and include citations/IDs in the model context. Evaluate recall and answer correctness against a full-context baseline before lowering context budgets.

### 3. Memory compression — evaluate before adopting

Mem0 may help avoid sending a full conversation history on every turn by retrieving selected memories. First compare its behavior with the existing agent memory/context services. It must support workspace isolation, user controls, source attribution, retention/deletion, and auditable updates before it can own production memory.

### 4. Lossy prompt compression — benchmark only

LLMLingua-2 can compress text aggressively, but token removal can discard a qualification, a financial caveat, a user instruction, a source citation, or a tool parameter. If evaluated, limit it to long, low-risk retrieved passages; never compress user instructions, policy/safety rules, tool schemas, financial amounts, source citations, or approval requirements. Run side-by-side quality tests and retain a no-compression fallback. Do not activate it by default.

## Open-weight model roadmap

1. **First benchmark:** Qwen3.5-35B-A3B-Instruct. The official Qwen repository lists Apache-2.0 for its open-weight series; vLLM's current supported-model matrix lists Qwen3.5 MoE. Use the same LiteLLM gateway, FIN-2 reservations, usage settlement, and ledger postings as hosted models.
2. **Next evaluation:** Qwen4-35B-A3B. The model is available, but current vLLM Ascend documentation describes its adaptation as experimental; keep it in evaluation, not production.
3. **High-end candidate:** DeepSeek-V3 (671B total parameters, 37B active). The official repository documents commercial use under its model license, but the total weight footprint and multi-node hardware requirements make this a later infrastructure-cost study, not an initial low-cost deployment.
4. Compare vLLM and SGLang on the same hardware/model/quantization. Measure quality, tool-call correctness, p50/p95 latency, tokens/sec, GPU memory, energy, cost per successful task, and failure/retry rates.
5. Add each approved model to the same model catalog with a versioned price/cost basis. Do not bypass LiteLLM or the MiFounders meter/ledger for self-hosted models.

## Acceptance gates before any savings claim

- Use a fixed, versioned evaluation set for planning, finance, research, code, and agent tool-use tasks.
- Compare exact task success, factuality, source-grounding, instruction retention, and tool-call correctness against the unoptimized baseline.
- Report both average and worst-case regressions; no production default if a critical task regresses.
- Include cache hit rate, actual uncached/cached tokens, total cost, infrastructure amortization, and cost per successful task.
- Keep all provider/open-weight models disabled until price, hardware, privacy, security, and budget controls are verified.

## Current status

Provider-native cached-input accounting is implemented in FIN-2. Qdrant, Mem0, LLMLingua, vLLM, and SGLang are documented as selected candidates or evaluation options; they have not been added as production dependencies or deployed. No GPU deployment or token-compression quality claim is made.
