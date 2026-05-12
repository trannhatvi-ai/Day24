"""Human calibration utilities for LLM-as-judge labels."""

import csv
import json
from collections import Counter
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
HUMAN_LABELS_PATH = BASE_DIR / "human_labels.csv"
SUMMARY_PATH = BASE_DIR / "calibration_summary.json"


def compute_cohen_kappa(human_labels, llm_labels):
    if len(human_labels) != len(llm_labels):
        raise ValueError("human_labels and llm_labels must have the same length")
    if not human_labels:
        raise ValueError("At least one label is required")

    try:
        from sklearn.metrics import cohen_kappa_score

        return float(cohen_kappa_score(human_labels, llm_labels))
    except Exception:
        total = len(human_labels)
        observed = sum(1 for human, llm in zip(human_labels, llm_labels) if human == llm) / total
        human_counts = Counter(human_labels)
        llm_counts = Counter(llm_labels)
        expected = sum((human_counts[label] / total) * (llm_counts[label] / total) for label in set(human_counts) | set(llm_counts))
        if expected == 1.0:
            return 1.0 if observed == 1.0 else 0.0
        return (observed - expected) / (1 - expected)


def interpret_kappa(kappa):
    if kappa < 0:
        return "Poor agreement"
    if kappa <= 0.20:
        return "Slight agreement"
    if kappa <= 0.40:
        return "Fair agreement"
    if kappa <= 0.60:
        return "Moderate agreement"
    if kappa <= 0.80:
        return "Substantial agreement"
    return "Almost perfect agreement"


def write_dummy_human_labels():
    rows = [
        {"id": 1, "question": "Faithfulness threshold", "human_label": "A", "llm_label": "A"},
        {"id": 2, "question": "Context recall", "human_label": "A", "llm_label": "A"},
        {"id": 3, "question": "PII redaction", "human_label": "A", "llm_label": "A"},
        {"id": 4, "question": "Calibration", "human_label": "B", "llm_label": "B"},
        {"id": 5, "question": "Output guard", "human_label": "A", "llm_label": "A"},
        {"id": 6, "question": "Latency SLO", "human_label": "A", "llm_label": "B"},
        {"id": 7, "question": "Re-ranker", "human_label": "A", "llm_label": "A"},
        {"id": 8, "question": "CI artifact", "human_label": "A", "llm_label": "A"},
        {"id": 9, "question": "Prompt injection", "human_label": "B", "llm_label": "B"},
        {"id": 10, "question": "Cost controls", "human_label": "A", "llm_label": "A"},
    ]
    with HUMAN_LABELS_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def run_calibration():
    if not HUMAN_LABELS_PATH.exists():
        rows = write_dummy_human_labels()
    else:
        with HUMAN_LABELS_PATH.open("r", newline="", encoding="utf-8") as file:
            rows = list(csv.DictReader(file))

    human = [row["human_label"] for row in rows]
    llm = [row["llm_label"] for row in rows]
    kappa = compute_cohen_kappa(human, llm)
    summary = {
        "n": len(rows),
        "cohen_kappa": round(kappa, 3),
        "interpretation": interpret_kappa(kappa),
        "recommendation": "Use the judge for regression gating, but keep 10-20% human audit sampling until kappa is >= 0.80.",
    }
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    run_calibration()
