#!/usr/bin/env python3
"""Benchmark conformance and local compute latency of the sensor matrix.

This is an engine-level benchmark: it does not measure microphone sampling,
speedtest/network latency, HTTP/database overhead, answer generation, or UI time.
"""

from __future__ import annotations

import json
import math
import platform
import statistics
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "disiai-backend"
RESULTS = ROOT / "evaluation" / "results"
sys.path.insert(0, str(BACKEND))

from engine import DetectedContext, Modality, recommend  # noqa: E402


def build_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    def add(case_id: str, bw: float | None, noise: float | None, expected: str) -> None:
        cases.append(
            {
                "id": case_id,
                "bandwidth_mbps": bw,
                "noise_db": noise,
                "expected": expected,
            }
        )

    # Nine representative cells from the 3 x 3 decision matrix.
    for bw_name, bw in (("slow", 1.5), ("medium", 3.0), ("fast", 8.0)):
        for noise_name, noise in (("quiet", 42.0), ("moderate", 58.0), ("noisy", 74.0)):
            if bw_name == "slow" or noise_name == "noisy":
                expected = "text"
            elif bw_name == "fast" and noise_name == "quiet":
                expected = "avatar"
            else:
                expected = "voice"
            add(f"matrix_{bw_name}_{noise_name}", bw, noise, expected)

    # Exact and just-over boundaries.
    add("bw_2_00", 2.0, 58.0, "text")
    add("bw_2_01", 2.0001, 58.0, "voice")
    add("bw_4_00", 4.0, 42.0, "voice")
    add("bw_4_01", 4.0001, 42.0, "avatar")
    add("noise_50_00", 3.0, 50.0, "voice")
    add("noise_50_01", 3.0, 50.0001, "voice")
    add("noise_65_00", 3.0, 65.0, "voice")
    add("noise_65_01", 3.0, 65.0001, "text")

    # Incomplete sensor data: text rule remains decisive when applicable;
    # otherwise the safe incomplete-data fallback is Text.
    add("partial_low_bw", 1.5, None, "text")
    add("partial_noisy", None, 74.0, "text")
    add("partial_fast_bw", 8.0, None, "text")
    add("partial_moderate_noise", None, 58.0, "text")
    add("both_unknown", None, None, "text")
    return cases


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def run(iterations: int = 20_000) -> dict[str, Any]:
    cases = build_cases()
    contexts = [
        (
            case,
            DetectedContext(
                bandwidth_mbps=case["bandwidth_mbps"],
                noise_db=case["noise_db"],
            ),
        )
        for case in cases
    ]

    records: list[dict[str, Any]] = []
    for case, context in contexts:
        actual = recommend(context, "Benchmark text must not affect modality").recommended_modality.value
        records.append({**case, "actual": actual, "correct": actual == case["expected"]})

    matrix_correct = sum(record["correct"] for record in records)
    switch_checks = 0
    switch_correct = 0
    switch_cases: list[dict[str, str | bool]] = []
    for record in records:
        for current in Modality:
            expected_switch = record["expected"] != current.value
            actual_switch = record["actual"] != current.value
            switch_checks += 1
            switch_correct += int(actual_switch == expected_switch)
            switch_cases.append(
                {
                    "case_id": record["id"],
                    "current_modality": current.value,
                    "recommended_modality": record["actual"],
                    "expected_switch": expected_switch,
                    "actual_switch": actual_switch,
                    "correct": actual_switch == expected_switch,
                }
            )

    for _ in range(1_000):
        case, context = contexts[_ % len(contexts)]
        recommend(context, case["id"])

    latency_us: list[float] = []
    for index in range(iterations):
        case, context = contexts[index % len(contexts)]
        started = time.perf_counter_ns()
        recommend(context, case["id"])
        latency_us.append((time.perf_counter_ns() - started) / 1_000)

    jakarta = timezone(timedelta(hours=7))
    summary = {
        "timestamp": datetime.now(jakarta).isoformat(timespec="seconds"),
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "scope": "engine-only; no sensors, network, HTTP, database, LLM answer generation, or UI",
        "cases": len(records),
        "matrix_rule_conformance": {
            "correct": matrix_correct,
            "total": len(records),
            "accuracy": matrix_correct / len(records) if records else None,
        },
        "switch_detection_conformance": {
            "correct": switch_correct,
            "total": switch_checks,
            "accuracy": switch_correct / switch_checks if switch_checks else None,
            "definition": "recommended_modality differs from current_modality",
        },
        "decision_engine_latency_microseconds": {
            "iterations": iterations,
            "mean": statistics.fmean(latency_us),
            "median": statistics.median(latency_us),
            "p95": percentile(latency_us, 0.95),
            "min": min(latency_us),
            "max": max(latency_us),
        },
        "cases_detail": records,
        "switch_checks_detail": switch_cases,
        "interpretation": (
            "Conformance to the implemented rule table, not empirical accuracy against user labels "
            "or evidence of generalization."
        ),
    }
    return summary


def write_results(report: dict[str, Any]) -> tuple[Path, Path]:
    RESULTS.mkdir(parents=True, exist_ok=True)
    json_path = RESULTS / "sensor_matrix_latest.json"
    md_path = RESULTS / "sensor_matrix_latest.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    matrix = report["matrix_rule_conformance"]
    switches = report["switch_detection_conformance"]
    latency = report["decision_engine_latency_microseconds"]
    lines = [
        "# Benchmark Mesin Sensor DISIAI",
        "",
        f"- Waktu pengukuran: `{report['timestamp']}` (UTC+07:00)",
        f"- Python: `{report['python_version']}`",
        f"- Platform: `{report['platform']}`",
        f"- Ruang lingkup: {report['scope']}.",
        "",
        "## Kesesuaian aturan",
        "",
        f"- Matriks + batas + data sensor parsial: **{matrix['correct']}/{matrix['total']}** "
        f"({matrix['accuracy'] * 100:.1f}%).",
        f"- Deteksi apakah rekomendasi berbeda dari mode aktif: **{switches['correct']}/{switches['total']}** "
        f"({switches['accuracy'] * 100:.1f}%).",
        "- Angka ini mengukur kesesuaian terhadap tabel aturan yang ditentukan, bukan akurasi empiris terhadap label pengguna.",
        "",
        "## Latensi komputasi engine",
        "",
        f"Pengukuran `{latency['iterations']:,}` pemanggilan `recommend()` pada objek sensor yang sudah tersedia:",
        "",
        "| Metrik | Latensi (µs) |",
        "|---|---:|",
        f"| Rata-rata | {latency['mean']:.2f} |",
        f"| Median | {latency['median']:.2f} |",
        f"| P95 | {latency['p95']:.2f} |",
        f"| Minimum | {latency['min']:.2f} |",
        f"| Maksimum | {latency['max']:.2f} |",
        "",
        "Latensi ini hanya waktu komputasi aturan. Pengukuran tidak mencakup izin/sampling mikrofon, speed test, request HTTP, database, generasi jawaban Qwen, TTS, atau tampilan UI.",
        "",
        "## Per kasus",
        "",
        "| Kasus | Bandwidth (Mbps) | Noise (dB) | Target | Aktual | Lulus |",
        "|---|---:|---:|---|---|---|",
    ]
    for case in report["cases_detail"]:
        bw = "—" if case["bandwidth_mbps"] is None else f"{case['bandwidth_mbps']:g}"
        noise = "—" if case["noise_db"] is None else f"{case['noise_db']:g}"
        lines.append(
            f"| {case['id']} | {bw} | {noise} | {case['expected']} | {case['actual']} | {'Ya' if case['correct'] else 'Tidak'} |"
        )
    lines += [
        "",
        "> Gunakan hasil ini sebagai uji konformansi prototipe. Jangan menyebutnya validasi usability atau akurasi generalisasi.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, md_path


if __name__ == "__main__":
    result = run()
    paths = write_results(result)
    print(f"Wrote {paths[0]}")
    print(f"Wrote {paths[1]}")
