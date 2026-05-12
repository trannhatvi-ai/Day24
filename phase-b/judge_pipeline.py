"""LLM-as-judge pipelines with pairwise and absolute scoring.

The default client is heuristic and deterministic. Replace it with a real LLM
client by implementing the same `pairwise(question, first_answer, second_answer)`
method and passing it into `PairwiseJudge`.
"""

import csv
import math
import statistics
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
PAIRWISE_PATH = BASE_DIR / "pairwise_results.csv"
ABSOLUTE_PATH = BASE_DIR / "absolute_scores.csv"


def _tokens(text):
    return {token.strip(".,:;!?()[]{}").lower() for token in text.split() if len(token.strip(".,:;!?()[]{}")) > 2}


def _clamp(value, low=1.0, high=5.0):
    return max(low, min(high, value))


class HeuristicJudgeClient:
    def pairwise(self, question, first_answer, second_answer):
        first_score = self._quality(question, first_answer)
        second_score = self._quality(question, second_answer)
        if abs(first_score - second_score) < 0.25:
            winner = "tie"
        else:
            winner = "first" if first_score > second_score else "second"
        return {
            "first_score": first_score,
            "second_score": second_score,
            "winner": winner,
            "reason": "Heuristic comparison using relevance, evidence terms, and concise length.",
        }

    def _quality(self, question, answer):
        question_terms = _tokens(question)
        answer_terms = _tokens(answer)
        overlap = len(question_terms & answer_terms) / max(1, len(question_terms))
        evidence_bonus = 0.45 if any(term in answer.lower() for term in ["source", "metric", "guardrail", "context"]) else 0.0
        ideal_length = 55
        length_penalty = min(1.2, abs(len(answer.split()) - ideal_length) / ideal_length)
        return round(_clamp(2.2 + overlap * 1.8 + evidence_bonus - length_penalty), 3)


class PairwiseJudge:
    def __init__(self, client=None):
        self.client = client or HeuristicJudgeClient()

    def compare(self, question, answer_a, answer_b):
        first_run = self.client.pairwise(question, answer_a, answer_b)
        swap_run = self.client.pairwise(question, answer_b, answer_a)

        answer_a_score = statistics.mean([float(first_run["first_score"]), float(swap_run["second_score"])])
        answer_b_score = statistics.mean([float(first_run["second_score"]), float(swap_run["first_score"])])

        margin = answer_a_score - answer_b_score
        if abs(margin) < 0.25:
            winner = "tie"
        else:
            winner = "A" if margin > 0 else "B"

        return {
            "answer_a_score": round(answer_a_score, 3),
            "answer_b_score": round(answer_b_score, 3),
            "winner": winner,
            "runs": 2,
            "first_run_margin": round(float(first_run["first_score"]) - float(first_run["second_score"]), 3),
            "swap_run_margin": round(float(swap_run["first_score"]) - float(swap_run["second_score"]), 3),
            "position_bias_delta": round(abs(float(first_run["first_score"]) - float(swap_run["first_score"])), 3),
            "reason": "Swap-and-average aggregation applied to reduce position bias.",
        }


class AbsoluteScorer:
    def score(self, question, answer, reference=""):
        question_terms = _tokens(question)
        answer_terms = _tokens(answer)
        reference_terms = _tokens(reference)

        relevance = _clamp(1 + 4 * len(question_terms & answer_terms) / max(1, len(question_terms)))
        factual = _clamp(1 + 4 * len(reference_terms & answer_terms) / max(1, len(reference_terms))) if reference_terms else 3.0
        conciseness = _clamp(5 - abs(len(answer.split()) - 45) / 18)
        helpfulness = _clamp(2.5 + 0.5 * sum(term in answer.lower() for term in ["because", "guardrail", "metric", "source", "latency"]))

        criteria = {
            "factual_accuracy": round(factual, 2),
            "relevance": round(relevance, 2),
            "conciseness": round(conciseness, 2),
            "helpfulness": round(helpfulness, 2),
        }
        overall = round(statistics.mean(criteria.values()), 2)
        return {"criteria": criteria, "overall": overall}


def sample_questions():
    base = [
        "How should faithfulness be measured in a RAG pipeline?",
        "Why does context recall matter for multi-hop questions?",
        "How can input guardrails reduce privacy risk?",
        "What does a judge calibration workflow compare?",
        "How should output safety be checked before returning an answer?",
        "Which SLOs should be monitored for a production RAG system?",
        "How can a re-ranker improve retrieval precision?",
        "Why should evaluation results be uploaded in CI?",
        "How can prompt injection attacks be detected?",
        "What cost controls help with monthly judge API usage?",
    ]
    return [base[idx % len(base)] for idx in range(30)]


def answer_pair(question, idx):
    strong = (
        f"For '{question}', use grounded source spans, metric thresholds, and guardrail telemetry. "
        "The answer should cite context and explain operational action."
    )
    weak = "It depends. Use a model and check the result later."
    if idx % 5 == 0:
        return weak, strong
    return strong, weak


def run_pairwise():
    judge = PairwiseJudge()
    rows = []
    for idx, question in enumerate(sample_questions(), start=1):
        answer_a, answer_b = answer_pair(question, idx)
        result = judge.compare(question, answer_a, answer_b)
        rows.append({"id": idx, "question": question, "answer_a": answer_a, "answer_b": answer_b, **result})

    with PAIRWISE_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def run_absolute():
    scorer = AbsoluteScorer()
    rows = []
    for idx, question in enumerate(sample_questions(), start=1):
        answer_a, _ = answer_pair(question, idx)
        reference = "Reliable RAG answers use grounded context, evaluation metrics, guardrails, and clear operational thresholds."
        score = scorer.score(question, answer_a, reference)
        rows.append({"id": idx, "question": question, "answer": answer_a, **score["criteria"], "overall": score["overall"]})

    with ABSOLUTE_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def main():
    pairwise = run_pairwise()
    absolute = run_absolute()
    print(f"Wrote {len(pairwise)} rows to {PAIRWISE_PATH}")
    print(f"Wrote {len(absolute)} rows to {ABSOLUTE_PATH}")


if __name__ == "__main__":
    main()
