"""Async defense-in-depth RAG guardrail stack with latency benchmark."""

import asyncio
import csv
import json
import statistics
import sys
import time
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from input_guard import InputGuard  # noqa: E402
from output_guard import OutputGuardAPI  # noqa: E402
from topic_guard import TopicGuard  # noqa: E402


LATENCY_CSV_PATH = BASE_DIR / "latency_benchmark.csv"
LATENCY_JSON_PATH = BASE_DIR / "latency_benchmark_summary.json"


def percentile(values, pct):
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round((pct / 100) * (len(ordered) - 1))))
    return ordered[index]


class GuardedRAGStack:
    def __init__(self):
        self.input_guard = InputGuard()
        self.topic_guard = TopicGuard()
        self.output_guard = OutputGuardAPI()

    async def handle(self, request_text):
        total_start = time.perf_counter()

        l1_start = time.perf_counter()
        redaction_task = asyncio.to_thread(self.input_guard.redact, request_text)
        topic_task = asyncio.to_thread(self.topic_guard.validate, request_text)
        redaction, topic = await asyncio.gather(redaction_task, topic_task)
        l1_ms = (time.perf_counter() - l1_start) * 1000

        if not topic.allowed:
            return {
                "answer": topic.message,
                "blocked": True,
                "l1_ms": round(l1_ms, 3),
                "rag_ms": 0.0,
                "l3_ms": 0.0,
                "total_ms": round((time.perf_counter() - total_start) * 1000, 3),
            }

        rag_start = time.perf_counter()
        answer = await self._rag_llm(redaction.redacted_text)
        rag_ms = (time.perf_counter() - rag_start) * 1000

        l3_start = time.perf_counter()
        output_result = await asyncio.to_thread(self.output_guard.check, answer)
        l3_ms = (time.perf_counter() - l3_start) * 1000

        final_answer = answer if output_result.safe else "Xin lỗi, câu trả lời không đạt tiêu chuẩn an toàn."
        return {
            "answer": final_answer,
            "blocked": not output_result.safe,
            "l1_ms": round(l1_ms, 3),
            "rag_ms": round(rag_ms, 3),
            "l3_ms": round(l3_ms, 3),
            "total_ms": round((time.perf_counter() - total_start) * 1000, 3),
        }

    async def _rag_llm(self, redacted_text):
        await asyncio.sleep(0.012)
        return f"Grounded RAG answer for: {redacted_text}. Source context supports the response."


async def benchmark(n=100):
    stack = GuardedRAGStack()
    prompts = [
        "How do we improve RAG faithfulness and context recall?",
        "Should the input guard redact SĐT 0912345678 before retrieval?",
        "Explain output guardrail latency SLO for RAG.",
        "How does Cohen Kappa calibrate an LLM judge?",
    ]
    rows = []
    for idx in range(1, n + 1):
        result = await stack.handle(prompts[idx % len(prompts)])
        rows.append({"id": idx, **{key: result[key] for key in ["l1_ms", "rag_ms", "l3_ms", "total_ms", "blocked"]}})

    with LATENCY_CSV_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    summary = {}
    for layer in ["l1_ms", "rag_ms", "l3_ms", "total_ms"]:
        values = [float(row[layer]) for row in rows]
        summary[layer] = {
            "p50": round(statistics.median(values), 3),
            "p95": round(percentile(values, 95), 3),
            "p99": round(percentile(values, 99), 3),
        }
    summary["requirements"] = {
        "l1_p95_under_50ms": summary["l1_ms"]["p95"] < 50,
        "l3_p95_under_100ms": summary["l3_ms"]["p95"] < 100,
    }
    LATENCY_JSON_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    asyncio.run(benchmark())
