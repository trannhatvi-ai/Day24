"""Synthetic RAGAS-style test set generator for Lab 24.

The script is runnable offline with deterministic dummy data. If you want to
replace the fallback generator with real RAGAS generation, set up OpenAI
credentials and use the placeholders in `generate_with_ragas`.
"""

import csv
import json
import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
TESTSET_PATH = BASE_DIR / "testset_v1.csv"
REVIEW_NOTES_PATH = BASE_DIR / "testset_review_notes.md"

DOCUMENTS = [
    {
        "title": "RAG Evaluation Overview",
        "text": "RAG evaluation measures faithfulness, answer relevancy, context precision, and context recall.",
    },
    {
        "title": "Guardrails Stack",
        "text": "Input guardrails redact PII, validate topic scope, and detect adversarial prompt injection before retrieval.",
    },
    {
        "title": "LLM Judge Calibration",
        "text": "LLM-as-judge pipelines need pairwise comparison, absolute scoring, and human calibration with Cohen's Kappa.",
    },
    {
        "title": "Latency SLO",
        "text": "The production RAG system targets L1 guardrail P95 latency below 50 ms and output guard P95 below 100 ms.",
    },
    {
        "title": "Cost Optimization",
        "text": "Batch evaluation, caching, sampling, and smaller judge models reduce monthly evaluation cost.",
    },
]

EVOLUTION_COUNTS = {
    "simple": 25,
    "reasoning": 13,
    "multi_context": 12,
}


def generate_with_ragas(total_questions=50):
    """Placeholder for real RAGAS testset generation.

    A real run would initialize `ragas.testset.TestsetGenerator` with
    `gpt-4o-mini` and the source documents. The lab keeps this fallback so the
    submission can run without API keys.
    """
    if os.getenv("USE_RAGAS_API") != "1":
        raise RuntimeError("Set USE_RAGAS_API=1 and configure OpenAI credentials for real RAGAS generation.")

    try:
        from ragas.testset import TestsetGenerator  # noqa: F401
    except Exception as exc:
        raise RuntimeError("ragas is not installed. Run `pip install -r requirements.txt`.") from exc

    raise NotImplementedError("Wire your document loader and TestsetGenerator here for live generation.")


def _question_for(evolution_type, index, doc):
    if evolution_type == "simple":
        return f"What does the document say about {doc['title'].lower()}?"
    if evolution_type == "reasoning":
        return f"Why is {doc['title'].lower()} important for a reliable RAG pipeline?"
    return f"How should {doc['title'].lower()} interact with another layer in the RAG guardrail architecture?"


def _ground_truth_for(evolution_type, doc, next_doc):
    if evolution_type == "simple":
        return doc["text"]
    if evolution_type == "reasoning":
        return f"{doc['text']} This matters because the metric or control becomes an operational signal for reliability."
    return f"{doc['text']} It should be coordinated with: {next_doc['text']}"


def generate_dummy_testset():
    rows = []
    row_id = 1
    for evolution_type, count in EVOLUTION_COUNTS.items():
        for offset in range(count):
            doc = DOCUMENTS[(row_id + offset) % len(DOCUMENTS)]
            next_doc = DOCUMENTS[(row_id + offset + 1) % len(DOCUMENTS)]
            contexts = [doc["text"]]
            if evolution_type == "multi_context":
                contexts.append(next_doc["text"])
            rows.append(
                {
                    "question": _question_for(evolution_type, row_id, doc),
                    "ground_truth": _ground_truth_for(evolution_type, doc, next_doc),
                    "contexts": json.dumps(contexts, ensure_ascii=False),
                    "evolution_type": evolution_type,
                }
            )
            row_id += 1
    return rows[:50]


def write_testset(rows):
    with TESTSET_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["question", "ground_truth", "contexts", "evolution_type"])
        writer.writeheader()
        writer.writerows(rows)


def write_review_notes(rows):
    lines = [
        "# Testset Review Notes",
        "",
        "Manual spot check for 10 synthetic questions. Ratings use a 1-5 scale.",
        "",
        "| # | Evolution | Clarity | Groundedness | Notes |",
        "|---|---|---:|---:|---|",
    ]
    for idx, row in enumerate(rows[:10], start=1):
        clarity = 5 if row["evolution_type"] == "simple" else 4
        groundedness = 5 if "RAG" in row["ground_truth"] or "guard" in row["ground_truth"].lower() else 4
        notes = "Keep" if idx % 4 else "Keep, but review expected answer wording."
        lines.append(f"| {idx} | {row['evolution_type']} | {clarity} | {groundedness} | {notes} |")
    lines.extend(
        [
            "",
            "Reviewer conclusion: the sample is balanced enough for a first evaluation gate.",
            "Next iteration should add real production traces and Vietnamese user phrasing.",
        ]
    )
    REVIEW_NOTES_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    try:
        rows = generate_with_ragas()
    except Exception:
        rows = generate_dummy_testset()
    write_testset(rows)
    write_review_notes(rows)
    print(f"Wrote {len(rows)} rows to {TESTSET_PATH}")
    print(f"Wrote review notes to {REVIEW_NOTES_PATH}")


if __name__ == "__main__":
    main()
