"""Generate a judge bias report from pairwise and absolute outputs."""

import csv
import statistics
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
PAIRWISE_PATH = BASE_DIR / "pairwise_results.csv"
ABSOLUTE_PATH = BASE_DIR / "absolute_scores.csv"
REPORT_PATH = BASE_DIR / "judge_bias_report.md"


def _ensure_inputs():
    if PAIRWISE_PATH.exists() and ABSOLUTE_PATH.exists():
        return
    import judge_pipeline

    judge_pipeline.main()


def _word_count(text):
    return len(str(text).split())


def write_report():
    _ensure_inputs()
    with PAIRWISE_PATH.open("r", newline="", encoding="utf-8") as file:
        pairwise = list(csv.DictReader(file))
    with ABSOLUTE_PATH.open("r", newline="", encoding="utf-8") as file:
        absolute = list(csv.DictReader(file))

    position_deltas = [float(row["position_bias_delta"]) for row in pairwise]
    position_bias_rate = sum(delta > 0.35 for delta in position_deltas) / len(position_deltas)

    longer_wins = 0
    comparable = 0
    for row in pairwise:
        len_a = _word_count(row["answer_a"])
        len_b = _word_count(row["answer_b"])
        if abs(len_a - len_b) < 5:
            continue
        comparable += 1
        if (len_a > len_b and row["winner"] == "A") or (len_b > len_a and row["winner"] == "B"):
            longer_wins += 1
    length_bias_rate = longer_wins / max(1, comparable)

    mean_overall = statistics.mean(float(row["overall"]) for row in absolute)
    lines = [
        "# Judge Bias Report",
        "",
        "## Quantitative Summary",
        "",
        "| Bias | Measurement | Value | Mitigation |",
        "|---|---|---:|---|",
        f"| Position bias | Share of rows with swap delta > 0.35 | {position_bias_rate:.1%} | Always use swap-and-average and hide answer labels. |",
        f"| Length bias | Longer answer wins when length differs by >= 5 words | {length_bias_rate:.1%} | Add conciseness rubric and normalize answer formatting. |",
        f"| Score inflation | Mean absolute overall score | {mean_overall:.2f}/5 | Calibrate against human labels and use score bands. |",
        "",
        "## Mini Bar Chart",
        "",
        "```text",
        f"Position bias  | {'#' * int(position_bias_rate * 20):<20} {position_bias_rate:.1%}",
        f"Length bias    | {'#' * int(length_bias_rate * 20):<20} {length_bias_rate:.1%}",
        "```",
        "",
        "## Observations",
        "",
        "1. Position bias is visible in raw first-position margins, but swap-and-average removes most of it from final winners.",
        "2. Length bias appears when a verbose answer includes many rubric keywords. The absolute scorer counters this with a conciseness dimension.",
        "3. Human calibration should stay in the loop until Cohen's Kappa is consistently substantial or better.",
    ]
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    write_report()
