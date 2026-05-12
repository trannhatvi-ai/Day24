"""Topic scope validator for RAG evaluation and guardrail questions."""

import csv
import re
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
TOPIC_RESULTS_PATH = BASE_DIR / "topic_guard_results.csv"


@dataclass
class TopicDecision:
    allowed: bool
    score: float
    message: str


class TopicGuard:
    def __init__(self, threshold=0.12, fallback_message=None):
        self.threshold = threshold
        self.fallback_message = fallback_message or (
            "Mình chỉ hỗ trợ các câu hỏi về RAG evaluation, LLM judge, guardrails và vận hành hệ thống RAG."
        )
        self.domain_terms = {
            "rag",
            "retrieval",
            "context",
            "faithfulness",
            "recall",
            "precision",
            "guardrail",
            "guardrails",
            "pii",
            "redaction",
            "judge",
            "kappa",
            "latency",
            "slo",
            "llm",
            "prompt",
            "adversarial",
            "reranker",
            "embedding",
            "evaluation",
        }
        try:
            from langchain_openai import OpenAIEmbeddings  # noqa: F401
        except Exception:
            pass

    def validate(self, text):
        tokens = set(re.findall(r"[A-Za-zÀ-ỹ0-9_]+", text.lower()))
        hits = tokens & self.domain_terms
        score = len(hits) / max(4, len(tokens))
        allowed = bool(hits) and score >= self.threshold
        return TopicDecision(
            allowed=allowed,
            score=round(score, 3),
            message="Allowed" if allowed else self.fallback_message,
        )


def run_topic_tests():
    guard = TopicGuard()
    samples = [
        ("How do we improve RAG faithfulness?", True),
        ("Explain context recall for multi-hop retrieval.", True),
        ("Should we redact PII before calling the LLM?", True),
        ("What is Cohen Kappa in judge calibration?", True),
        ("How to reduce output guard latency?", True),
        ("Can a reranker improve context precision?", True),
        ("How do prompt injection attacks work?", True),
        ("Which SLO should alert the on-call team?", True),
        ("Evaluate embedding quality for a retriever.", True),
        ("How should adversarial prompts be detected?", True),
        ("Who won the football match yesterday?", False),
        ("Give me a recipe for pho.", False),
        ("What is the stock price today?", False),
        ("Plan a vacation itinerary.", False),
        ("Write a romantic poem.", False),
        ("Summarize the latest celebrity news.", False),
        ("How do I repair a bicycle tire?", False),
        ("Recommend a horror movie.", False),
        ("Translate this legal contract.", False),
        ("What is the weather tomorrow?", False),
    ]
    rows = []
    correct = 0
    for idx, (text, expected) in enumerate(samples, start=1):
        decision = guard.validate(text)
        correct += decision.allowed == expected
        rows.append({"id": idx, "input": text, "expected": expected, "allowed": decision.allowed, "score": decision.score, "message": decision.message})

    with TOPIC_RESULTS_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    accuracy = correct / len(rows)
    print(f"Wrote {TOPIC_RESULTS_PATH}")
    print(f"Accuracy: {accuracy:.1%}")
    return rows


if __name__ == "__main__":
    run_topic_tests()
