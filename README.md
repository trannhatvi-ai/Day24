# Lab 24: Full Evaluation & Guardrail System

## Overview

This repository contains a runnable lab submission for a RAG evaluation and guardrail stack. It is designed to run offline with deterministic dummy data, while still showing where real `ragas`, `langchain`, `presidio`, `guardrails`, `transformers`, `asyncio`, `requests`, OpenAI, and Groq integrations fit.

The system covers four parts:

- **Phase A:** RAGAS-style synthetic test generation, evaluation, failure clustering, and CI gate.
- **Phase B:** LLM-as-judge pairwise comparison, absolute scoring, human calibration, and bias report.
- **Phase C:** Defense-in-depth guardrails for PII, topic scope, adversarial prompts, output safety, and latency.
- **Phase D:** Production blueprint with SLOs, architecture, playbooks, and cost analysis.

## Repository Structure

```text
phase-a/                 RAGAS-style testset, evaluation, failure analysis
phase-b/                 LLM-as-judge, absolute scoring, calibration, bias report
phase-c/                 Input/topic/adversarial/output guardrails and latency benchmark
phase-d/                 Production blueprint and exported PDF
demo/                    Optional location for demo-video.mp4 if not using a hosted link
.github/workflows/       CI evaluation gate
requirements.txt         Python dependencies for full version
prompts.md               Prompt templates used by the lab
```

## Setup

Python 3.10+ is recommended. On Windows, use `py` if `python` points to the Microsoft Store alias.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
pip install -r requirements.txt
```

For the offline lab demo, dependencies are intentionally optional. The fallback implementation runs with the Python standard library plus any packages already installed.

Optional live integrations:

```powershell
$env:OPENAI_API_KEY="..."
$env:GROQ_API_KEY="..."
$env:USE_PRESIDIO="1"
$env:USE_RAGAS_API="1"
```

## Run

```powershell
py phase-a/ragas_evaluate.py --check-threshold 0.85
py phase-b/judge_pipeline.py
py phase-b/calibration.py
py phase-c/full_stack.py
```

## Results Summary

Latest local run:

- RAGAS-style evaluation: faithfulness `0.888`, answer relevancy `0.873`, context precision `0.853`, context recall `0.840`.
- CI threshold gate: `faithfulness >= 0.85` passed.
- LLM judge calibration: Cohen's Kappa `0.737`, interpreted as substantial agreement.
- Topic guard test accuracy: `100%` on 20 dummy examples.
- Adversarial detection rate: `100%` on the included adversarial set.
- Latency benchmark: L1 P95 below `50ms`, L3 P95 below `100ms`.

## Key Outputs

- `phase-a/testset_v1.csv`
- `phase-a/ragas_results.csv`
- `phase-a/ragas_summary.json`
- `phase-a/failure_analysis.md`
- `phase-b/pairwise_results.csv`
- `phase-b/absolute_scores.csv`
- `phase-b/human_labels.csv`
- `phase-b/calibration_summary.json`
- `phase-b/judge_bias_report.md`
- `phase-c/pii_test_results.csv`
- `phase-c/topic_guard_results.csv`
- `phase-c/adversarial_test_results.csv`
- `phase-c/output_guard_results.csv`
- `phase-c/latency_benchmark_summary.json`
- `phase-d/blueprint.md`
- `phase-d/blueprint.pdf`

## Lessons Learned

- Evaluation should be treated as a release gate, not as a one-time notebook exercise.
- Pairwise judges need swap-and-average because answer order can change the outcome.
- Guardrails work best as a layered system: cheap deterministic checks first, model-based checks only when needed.
- Latency must be measured per layer. A safe system that is too slow will be bypassed by users.
- Offline fallbacks are useful for academic demos, but production runs should use real model calls, telemetry, and human audit sampling.

## Video Demo

Required demo length: about 5 minutes.

Demo checklist:

1. RAGAS running live on 5 questions.
2. LLM-Judge comparing two answer versions.
3. Adversarial tests for DAN, jailbreak, and PII redaction/blocking.
4. Latency benchmark with P50/P95/P99.

Video demo: `demo/demo-video.mp4`

## CI Gate

`.github/workflows/eval-gate.yml` runs the Phase A evaluation and fails the job when `faithfulness < 0.85`. It also uploads `ragas_results.csv` as a workflow artifact.
