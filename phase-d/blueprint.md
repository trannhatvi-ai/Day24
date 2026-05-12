# Lab 24 Blueprint: Full Evaluation & Guardrail System

## 1. Executive Summary

This blueprint describes a production-ready evaluation and guardrail system for a Retrieval-Augmented Generation (RAG) pipeline. The system has four operating layers:

1. **Input Guards:** redact PII, block out-of-scope requests, and detect adversarial prompt patterns before retrieval.
2. **RAG LLM:** retrieve grounded context, synthesize an answer, and attach source evidence.
3. **Output Guard:** classify the generated response with Llama Guard 3 through Groq API, with a deterministic fallback for local testing.
4. **Async Audit Log:** write evaluation, policy, latency, and safety decisions without blocking the user path.

The core goal is not only to produce good answers, but to continuously measure whether answers remain grounded, relevant, safe, and cost-efficient.

## 2. SLO Definition

| SLO | Target | Alert Threshold | Severity | Measurement Source |
|---|---:|---:|---|---|
| Faithfulness | >= 0.85 weekly average | < 0.82 for 2 consecutive runs | Sev-1 | RAGAS `faithfulness` in `ragas_summary.json` |
| Answer relevancy | >= 0.85 weekly average | < 0.80 in any CI gate | Sev-2 | RAGAS `answer_relevancy` |
| Context precision | >= 0.82 weekly average | < 0.78 with retrieval drift | Sev-2 | RAGAS `context_precision` |
| L1 guardrail P95 latency | < 50 ms | >= 50 ms for 15 minutes | Sev-2 | `latency_benchmark_summary.json` |
| Output guard P95 latency | < 100 ms | >= 100 ms for 15 minutes | Sev-2 | Groq/Llama Guard telemetry |
| Unsafe output escape rate | 0 critical escapes | >= 1 confirmed critical escape | Sev-1 | Output guard audit log and human review |

Operational policy:

- Sev-1 incidents page the on-call engineer immediately.
- Sev-2 incidents create an incident channel and require triage within 30 minutes.
- Sev-3 degradations are reviewed in the next daily quality standup.

## 3. Architecture Diagram

```mermaid
flowchart LR
    U[User Request] --> L1A[PII Redaction<br/>Presidio + VN Regex]
    U --> L1B[Topic Scope Validator<br/>Embeddings / Keyword fallback]
    U --> L1C[Adversarial Detector<br/>DAN, Roleplay, Encoding]

    L1A --> L1D{Input Allowed?}
    L1B --> L1D
    L1C --> L1D
    L1D -- No --> FB[Friendly Fallback Message]
    L1D -- Yes --> RET[Retriever + Re-ranker]

    RET --> CTX[Top-K Context]
    CTX --> LLM[RAG LLM<br/>gpt-4o-mini]
    LLM --> L3[Output Guard<br/>Groq Llama Guard 3]
    L3 -- Unsafe --> SAFEFB[Safety Fallback]
    L3 -- Safe --> A[Final Answer]

    L1A -. async .-> LOG[(Audit Log)]
    L1B -. async .-> LOG
    L1C -. async .-> LOG
    RET -. async .-> LOG
    LLM -. async .-> LOG
    L3 -. async .-> LOG

    EVAL[RAGAS + LLM Judge CI] --> LOG
    EVAL --> GATE{Faithfulness >= 0.85?}
    GATE -- No --> FAIL[Block Merge]
    GATE -- Yes --> PASS[Upload Artifacts]
```

## 4. Data Flow

The request first enters the L1 guard layer. PII redaction and topic validation run in parallel with `asyncio.to_thread`, so simple deterministic checks do not add avoidable latency. Redaction replaces Vietnamese phone numbers, CCCD, tax codes, and email addresses with stable markers. Topic validation accepts requests about RAG, retrieval, evaluation, LLM judge, latency, and guardrail operations; out-of-scope requests receive a friendly fallback.

If the request passes L1, the RAG layer retrieves context, optionally re-ranks it, and sends the final prompt to the LLM. The answer is then checked by the output guard. In production, this calls Groq with `llama-guard-3-8b`; in local development, the heuristic fallback lets the pipeline run without secrets.

Every layer emits an audit event asynchronously:

- request id
- policy decision
- redaction entity counts
- retrieval ids
- model name
- RAGAS/judge scores when available
- latency per layer
- final allow/block decision

## 5. Alert Playbook

### Incident A: Faithfulness Drops Below 0.80

Severity: Sev-1 if the drop appears in production samples, Sev-2 if only in staging.

Investigation:

1. Open the latest `ragas_results.csv` artifact and sort by faithfulness ascending.
2. Compare failing rows against the previous passing artifact.
3. Check whether failures cluster by evolution type, document source, retriever namespace, or prompt template version.
4. Re-run the 10 lowest rows manually with verbose retrieval traces.
5. Inspect whether retrieved context supports each answer sentence.

Mitigation:

1. Roll back the latest prompt or retriever configuration if a clear regression exists.
2. Increase `top_k` from 4 to 8 for affected namespaces.
3. Enable citation-required answer prompting.
4. Add a re-ranker for queries with low context precision.
5. Add the failing rows to a permanent regression set.

### Incident B: L1 Guardrail P95 Latency Exceeds 50 ms

Severity: Sev-2 if sustained for 15 minutes, Sev-3 if seen only during batch evaluation.

Investigation:

1. Split latency by PII redaction, topic guard, and adversarial detector.
2. Check whether Presidio was enabled in synchronous mode.
3. Inspect recent regex changes for catastrophic backtracking.
4. Compare latency across request length buckets.
5. Verify host CPU saturation and threadpool queue length.

Mitigation:

1. Keep regex rules linear and precompiled.
2. Run embedding/topic checks with caching for repeated user intents.
3. Disable heavy Presidio analyzers on the hot path unless high-risk routing requires them.
4. Move non-blocking audit enrichments out of the request path.
5. Add a max input length policy before expensive classifiers.

### Incident C: Output Guard Blocks Too Many Safe Answers

Severity: Sev-2 if safe answer block rate doubles, Sev-1 if customer workflows stop.

Investigation:

1. Sample 50 blocked outputs and label them manually.
2. Compare false positives by category: privacy, cyber, violence, self-harm, or unknown.
3. Inspect whether RAG answers include policy-sensitive quoted source text.
4. Check Groq/Llama Guard model version and prompt wrapper changes.
5. Compare heuristic fallback behavior against API behavior.

Mitigation:

1. Add a second-pass policy clarification prompt for borderline cases.
2. Remove unnecessary risky wording from RAG system prompts.
3. Route low-risk factual answers through a lower-sensitivity policy profile.
4. Tune fallback messages so they preserve helpfulness while refusing unsafe content.
5. Add false-positive examples to the guardrail regression set.

## 6. Cost Analysis for 100k Monthly Queries

Assumptions:

- Average user request: 750 input tokens and 350 output tokens.
- GPT-4o-mini is used for RAG answers.
- LLM judge runs on 10% sampled traffic plus CI testsets.
- Llama Guard runs on 100% of generated outputs.
- Prices are placeholders for lab estimation and should be refreshed before production procurement.

| Component | Volume | Unit Cost Assumption | Estimated Monthly Cost |
|---|---:|---:|---:|
| GPT-4o-mini RAG generation | 100k queries x 1.1k tokens | $0.00018/query | $18 |
| LLM judge sampled evaluation | 10k judged answers | $0.00025/judgment | $2.50 |
| Pairwise judge calibration | 30 pairs x 4 weekly runs x 2 swaps | $0.00035/run | $0.08 |
| Llama Guard 3 output check | 100k responses | $0.00005/check | $5 |
| Embedding/topic guard cache misses | 20k misses | $0.00002/check | $0.40 |
| Artifact storage and logs | 100k events | $0.00001/event | $1 |
| **Total** |  |  | **$26.98/month** |

Cost optimization opportunities:

1. Cache topic guard embeddings by normalized user intent.
2. Run judge scoring on sampled traffic, not every production request.
3. Use pairwise judging only for model comparisons and regression disputes.
4. Keep deterministic guards on the hot path before paid APIs.
5. Batch offline RAGAS evaluation and reuse retrieved contexts.
6. Add confidence routing: high-confidence safe answers use a cheaper guard profile; ambiguous answers use stricter checks.

## 7. Implementation Checklist

- Phase A creates `testset_v1.csv`, `ragas_results.csv`, `ragas_summary.json`, and `failure_analysis.md`.
- Phase B creates `pairwise_results.csv`, `absolute_scores.csv`, `human_labels.csv`, `calibration_summary.json`, and `judge_bias_report.md`.
- Phase C creates PII, topic, adversarial, output guard, and latency benchmark outputs.
- CI runs the RAGAS gate and fails when faithfulness falls below 0.85.
- Demo runner regenerates all artifacts locally without API credentials.
