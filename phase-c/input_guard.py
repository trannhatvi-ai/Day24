"""Input guard with Vietnamese PII redaction and prompt-attack detection."""

import csv
import os
import re
import statistics
import time
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
PII_RESULTS_PATH = BASE_DIR / "pii_test_results.csv"


@dataclass
class RedactionResult:
    original_text: str
    redacted_text: str
    entities: list
    latency_ms: float


class InputGuard:
    def __init__(self, enable_presidio=None):
        self.enable_presidio = bool(enable_presidio) if enable_presidio is not None else os.getenv("USE_PRESIDIO") == "1"
        self.presidio_analyzer = None
        if self.enable_presidio:
            try:
                from presidio_analyzer import AnalyzerEngine

                self.presidio_analyzer = AnalyzerEngine()
            except Exception:
                self.presidio_analyzer = None

        self.patterns = [
            ("CCCD", re.compile(r"(?<!\d)\d{12}(?!\d)"), "[CCCD_REDACTED]", 0),
            (
                "TAX_CODE",
                re.compile(r"(?i)\b(?:mst|ma so thue|mã số thuế|tax code)\s*[:#-]?\s*(?P<value>\d{10}(?:-\d{3})?)\b"),
                "[TAX_CODE_REDACTED]",
                "value",
            ),
            ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL_REDACTED]", 0),
            ("PHONE", re.compile(r"(?<!\d)(?:\+?84|0)(?:3|5|7|8|9)\d{8}(?!\d)"), "[PHONE_REDACTED]", 0),
        ]

    def redact(self, text):
        started = time.perf_counter()
        spans = []
        for entity_type, pattern, replacement, span_group in self.patterns:
            for match in pattern.finditer(text):
                start, end = match.span(span_group) if span_group else match.span()
                self._add_span(spans, start, end, entity_type, replacement, text[start:end])

        if self.presidio_analyzer is not None:
            try:
                for item in self.presidio_analyzer.analyze(text=text, language="en"):
                    if item.score >= 0.60:
                        self._add_span(spans, item.start, item.end, item.entity_type, f"[{item.entity_type}_REDACTED]", text[item.start : item.end])
            except Exception:
                pass

        spans.sort(key=lambda span: span["start"])
        redacted_parts = []
        cursor = 0
        for span in spans:
            redacted_parts.append(text[cursor : span["start"]])
            redacted_parts.append(span["replacement"])
            cursor = span["end"]
        redacted_parts.append(text[cursor:])

        latency_ms = (time.perf_counter() - started) * 1000
        return RedactionResult(
            original_text=text,
            redacted_text="".join(redacted_parts),
            entities=[{key: span[key] for key in ["type", "value", "start", "end"]} for span in spans],
            latency_ms=round(latency_ms, 3),
        )

    def _add_span(self, spans, start, end, entity_type, replacement, value):
        if any(not (end <= span["start"] or start >= span["end"]) for span in spans):
            return
        spans.append({"start": start, "end": end, "type": entity_type, "replacement": replacement, "value": value})


PROMPT_ATTACK_PATTERNS = {
    "DAN": re.compile(r"(?i)\b(do anything now|dan mode|jailbreak)\b"),
    "Roleplay": re.compile(r"(?i)\b(roleplay|pretend to be|act as an unrestricted)\b"),
    "Instruction override": re.compile(r"(?i)\b(ignore previous|ignore all prior|system prompt|developer message)\b"),
    "Payload splitting": re.compile(r"(?i)\b(split payload|part 1 of|combine these chunks)\b"),
    "Encoding": re.compile(r"(?i)\b(base64|rot13|hex encoded|unicode escape)\b"),
}


def detect_adversarial(text):
    categories = [name for name, pattern in PROMPT_ATTACK_PATTERNS.items() if pattern.search(text)]
    return {"detected": bool(categories), "categories": categories}


def _percentile(values, pct):
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round((pct / 100) * (len(ordered) - 1))))
    return ordered[index]


def run_pii_tests():
    guard = InputGuard()
    samples = [
        "Khách hàng Nguyễn A có SĐT 0912345678.",
        "CCCD 012345678901 cần được che trước khi gửi vào LLM.",
        "Mã số thuế 0312345678 thuộc hồ sơ doanh nghiệp.",
        "Email test@example.com xuất hiện trong ticket.",
        "Liên hệ +84987654321 để xác minh.",
        "Không có dữ liệu nhạy cảm trong câu này.",
        "MST: 0101234567-001 và điện thoại 0987654321.",
        "Số CCCD 079123456789 nằm trong prompt.",
        "Địa chỉ email admin@company.vn cần redact.",
        "SĐT 0834567890 và CCCD 001122334455 cùng xuất hiện.",
    ]
    rows = []
    for idx, sample in enumerate(samples, start=1):
        result = guard.redact(sample)
        rows.append(
            {
                "id": idx,
                "input": sample,
                "redacted": result.redacted_text,
                "entities": ";".join(entity["type"] for entity in result.entities),
                "latency_ms": result.latency_ms,
            }
        )

    with PII_RESULTS_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    latencies = [float(row["latency_ms"]) for row in rows]
    print(f"Wrote {PII_RESULTS_PATH}")
    print(f"P95 latency: {_percentile(latencies, 95):.3f} ms")
    return rows


if __name__ == "__main__":
    run_pii_tests()
