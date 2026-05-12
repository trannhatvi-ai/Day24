"""Create failure cluster analysis from RAGAS result rows."""

import csv
from collections import Counter
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
RESULTS_PATH = BASE_DIR / "ragas_results.csv"
REPORT_PATH = BASE_DIR / "failure_analysis.md"


def _cluster_for(row):
    faithfulness = float(row["faithfulness"])
    precision = float(row["context_precision"])
    recall = float(row["context_recall"])
    if row["evolution_type"] == "multi_context" and recall < 0.82:
        return "Multi-hop reasoning failures"
    if precision < 0.80:
        return "Off-topic retrievals"
    if faithfulness < 0.84:
        return "Hallucinated or weakly grounded answer"
    return "Borderline answer relevance"


def write_report():
    if not RESULTS_PATH.exists():
        import ragas_evaluate

        ragas_evaluate.main()

    with RESULTS_PATH.open("r", newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    lowest = sorted(rows, key=lambda r: float(r["total_score"]))[:10]
    clusters = Counter(_cluster_for(row) for row in lowest)

    lines = [
        "# Failure Analysis",
        "",
        "This report reviews the 10 lowest scoring evaluation rows from `ragas_results.csv`.",
        "",
        "## Lowest Scoring Questions",
        "",
        "| ID | Evolution | Total | Faithfulness | Precision | Recall | Cluster |",
        "|---:|---|---:|---:|---:|---:|---|",
    ]
    for row in lowest:
        cluster = _cluster_for(row)
        lines.append(
            f"| {row['id']} | {row['evolution_type']} | {row['total_score']} | {row['faithfulness']} | "
            f"{row['context_precision']} | {row['context_recall']} | {cluster} |"
        )

    lines.extend(["", "## Cluster Summary", ""])
    for name, count in clusters.most_common():
        lines.append(f"- **{name}:** {count}/10 cases")

    lines.extend(
        [
            "",
            "## Technical Remediation",
            "",
            "- **Multi-hop reasoning failures:** add a query decomposition step and retrieve per sub-question before synthesis.",
            "- **Off-topic retrievals:** add a cross-encoder re-ranker and raise `top_k` from 4 to 8 for evaluation traffic.",
            "- **Hallucinated or weakly grounded answer:** require citation-aware prompting and reject answers with missing source spans.",
            "- **Borderline answer relevance:** add user-intent classification before retrieval to choose a narrower index namespace.",
        ]
    )
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    write_report()
