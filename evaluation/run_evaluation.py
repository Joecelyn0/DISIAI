#!/usr/bin/env python3
"""Runner evaluasi end-to-end Tahap 5 untuk DISIAI.

Mengirim setiap skenario ke /recommend lalu /confirm, mengambil baris
evaluation_log dari /evaluations, menghitung metrik, dan menyimpan hasil JSON
plus laporan Markdown. Hanya memakai stdlib Python.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
SCENARIO_PATH = ROOT / "scenarios.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument(
        "--use-llm",
        choices=["server", "true", "false"],
        default="server",
        help="'server' memakai default .env; true/false mengirim use_llm eksplisit.",
    )
    parser.add_argument("--limit", type=int, default=0, help="Batasi jumlah skenario.")
    parser.add_argument("--category", default="", help="Filter kategori, mis. text/voice/avatar.")
    parser.add_argument("--scenario", default="", help="Filter id skenario, dipisah koma.")
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument(
        "--output-dir",
        default=str(ROOT / "results"),
        help="Direktori output hasil evaluasi.",
    )
    return parser.parse_args()


def request_json(
    base_url: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 240.0,
) -> Any:
    url = f"{base_url.rstrip('/')}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"{method} {path} -> HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{method} {path} -> {exc.reason}") from exc


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 1)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    value = ordered[lower] + (ordered[upper] - ordered[lower]) * weight
    return round(value, 1)


def latency_stats(values: list[int | None]) -> dict[str, float | int | None]:
    clean = [int(value) for value in values if value is not None]
    if not clean:
        return {"count": 0, "min": None, "mean": None, "median": None, "p95": None, "max": None}
    return {
        "count": len(clean),
        "min": min(clean),
        "mean": round(statistics.fmean(clean), 1),
        "median": round(statistics.median(clean), 1),
        "p95": percentile(clean, 0.95),
        "max": max(clean),
    }


def preview(text: str, limit: int = 240) -> str:
    cleaned = " ".join(str(text).split())
    return cleaned if len(cleaned) <= limit else f"{cleaned[:limit]}…"


FIXED_MODALITY_BASELINES = (
    ("text", "Statis: selalu text"),
    ("voice", "Statis: selalu voice"),
    ("avatar", "Statis: selalu avatar"),
)


def compute_baselines(scored: list[dict[str, Any]]) -> dict[str, Any]:
    """Akurasi sistem manual/statis pada label skenario yang sama.

    Baseline ini tidak memanggil engine. Dua bentuk yang dihitung:
    - `static_input`: sistem tidak pernah berpindah modalitas.
    - `always_<modalitas>`: sistem memakai satu modalitas untuk semua input.
    """
    total = len(scored)
    if total == 0:
        return {
            "scored_scenarios": 0,
            "systems": [],
            "static_input_switch_accuracy": None,
        }

    def entry(baseline_id: str, label: str, correct: int) -> dict[str, Any]:
        return {
            "id": baseline_id,
            "label": label,
            "correct": correct,
            "total": total,
            "accuracy": round(correct / total, 4),
        }

    systems = [
        entry(
            "static_input",
            "Statis: pertahankan modalitas input (tanpa switch)",
            sum(
                1
                for record in scored
                if record.get("input_modality") == record.get("expected_modality")
            ),
        )
    ]
    for modality, label in FIXED_MODALITY_BASELINES:
        systems.append(
            entry(
                f"always_{modality}",
                label,
                sum(
                    1
                    for record in scored
                    if record.get("expected_modality") == modality
                ),
            )
        )

    # Sistem statis tidak pernah melaporkan switch, jadi deteksinya benar hanya
    # pada skenario yang memang tidak membutuhkan perpindahan modalitas.
    no_switch_needed = sum(
        1
        for record in scored
        if record.get("expected_modality") == record.get("input_modality")
    )
    return {
        "scored_scenarios": total,
        "systems": systems,
        "static_input_switch_accuracy": round(no_switch_needed / total, 4),
    }


def run_scenario(
    scenario: dict[str, Any],
    *,
    base_url: str,
    use_llm: str,
    timeout: float,
    run_id: str,
) -> dict[str, Any]:
    conversation_id = f"eval-{run_id}-{scenario['id']}"
    recommend_payload: dict[str, Any] = {
        "conversation_id": conversation_id,
        "text": scenario["text"],
        "input_modality": scenario["input_modality"],
        "bandwidth": scenario["bandwidth"],
    }
    if use_llm != "server":
        recommend_payload["use_llm"] = use_llm == "true"

    started = time.perf_counter()
    recommendation = request_json(
        base_url, "POST", "/recommend", recommend_payload, timeout
    )
    recommend_ms = int((time.perf_counter() - started) * 1000)

    started = time.perf_counter()
    confirmation = request_json(
        base_url,
        "POST",
        "/confirm",
        {
            "conversation_id": conversation_id,
            "message_id": recommendation["message_id"],
            "decision": scenario["decision"],
        },
        timeout,
    )
    confirm_ms = int((time.perf_counter() - started) * 1000)

    query = urllib.parse.urlencode(
        {"conversation_id": conversation_id, "limit": 1}
    )
    logs = request_json(base_url, "GET", f"/evaluations?{query}", None, timeout).get(
        "logs", []
    )
    stored_log = logs[0] if logs else {}

    required = [
        "message_id",
        "detected_context",
        "recommended_modality",
        "modality_switch_detected",
        "from_modality",
        "to_modality",
        "reason",
        "confidence",
        "requires_user_confirmation",
    ]
    missing_fields = [field for field in required if field not in recommendation]

    detected = recommendation.get("detected_context", {})
    expected_modality = scenario.get("expected_modality")
    actual_modality = recommendation.get("recommended_modality")
    expected_switch = (
        expected_modality != scenario["input_modality"]
        if expected_modality is not None
        else None
    )
    actual_switch = bool(recommendation.get("modality_switch_detected"))

    expected_context = scenario.get("expected_context") or {}
    context_matches = {
        field: detected.get(field) == expected_value
        for field, expected_value in expected_context.items()
    }

    decision = scenario["decision"]
    expected_active = (
        recommendation.get("to_modality")
        if decision == "accept"
        else recommendation.get("from_modality")
    )
    active_modality = confirmation.get("active_modality")
    media = confirmation.get("media") or {}
    stored_latency = stored_log.get("switching_latency_ms")

    return {
        "status": "ok",
        "id": scenario["id"],
        "category": scenario["category"],
        "name": scenario["name"],
        "note": scenario.get("note", ""),
        "conversation_id": conversation_id,
        "text": scenario["text"],
        "input_modality": scenario["input_modality"],
        "bandwidth": scenario["bandwidth"],
        "expected_modality": expected_modality,
        "actual_modality": actual_modality,
        "modality_correct": (
            None if expected_modality is None else expected_modality == actual_modality
        ),
        "expected_context": expected_context or None,
        "detected_context": detected,
        "context_matches": context_matches or None,
        "confidence": recommendation.get("confidence"),
        "scores": recommendation.get("scores", {}),
        "reason": recommendation.get("reason", ""),
        "missing_fields": missing_fields,
        "expected_switch": expected_switch,
        "actual_switch": actual_switch,
        "switch_correct": (
            None if expected_switch is None else expected_switch == actual_switch
        ),
        "from_modality": recommendation.get("from_modality"),
        "to_modality": recommendation.get("to_modality"),
        "requires_user_confirmation": recommendation.get(
            "requires_user_confirmation"
        ),
        "decision": decision,
        "active_modality": active_modality,
        "decision_honored": active_modality == expected_active,
        "answer_preview": preview(confirmation.get("answer", "")),
        "media": {
            "has_audio": bool(media.get("audio_url")),
            "has_video": bool(media.get("video_url")),
            "fallback": bool(media.get("fallback")),
            "voice_error": media.get("voice_error"),
        },
        "latency_ms": {
            "recommend_client": recommend_ms,
            "confirm_client": confirm_ms,
            "stored_switching": stored_latency,
        },
        "evaluation_log": {
            "id": stored_log.get("id"),
            "timestamp": stored_log.get("timestamp"),
            "user_decision": stored_log.get("user_decision"),
            "recommended_modality": stored_log.get("recommended_modality"),
            "target_modality": stored_log.get("target_modality"),
            "modality_switch_detected": stored_log.get("modality_switch_detected"),
            "from_modality": stored_log.get("from_modality"),
            "to_modality": stored_log.get("to_modality"),
        },
    }


def analyze(records: list[dict[str, Any]], health: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    ok = [record for record in records if record["status"] == "ok"]
    # Error records still belong to the scored denominator so a failed request
    # cannot silently inflate accuracy.
    scored = [record for record in records if record.get("expected_modality") is not None]
    exploratory = [record for record in ok if record["expected_modality"] is None]

    modality_correct = sum(1 for record in scored if record.get("modality_correct") is True)
    switch_correct = sum(1 for record in scored if record.get("switch_correct") is True)
    accepted = sum(1 for record in ok if record["decision"] == "accept")

    field_totals: dict[str, list[bool]] = defaultdict(list)
    for record in scored:
        for field, matched in (record.get("context_matches") or {}).items():
            field_totals[field].append(bool(matched))

    confusion: Counter[str] = Counter()
    for record in scored:
        confusion[
            f"{record['expected_modality']} → {record.get('actual_modality') or 'error'}"
        ] += 1

    context_distribution = {
        field: dict(Counter(record["detected_context"].get(field) for record in ok))
        for field in ("intent", "urgency", "situation", "bandwidth")
    }

    findings: list[str] = []
    for record in scored:
        if record["status"] == "error":
            findings.append(f"{record['id']}: gagal — {record.get('error', 'unknown error')}")
            continue
        if not record["modality_correct"]:
            findings.append(
                f"{record['id']}: diharapkan {record['expected_modality']}, "
                f"engine memilih {record['actual_modality']}."
            )
        wrong_fields = [
            field for field, matched in (record.get("context_matches") or {}).items()
            if not matched
        ]
        if wrong_fields:
            findings.append(
                f"{record['id']}: konteks berbeda pada {', '.join(wrong_fields)}."
            )
    for record in exploratory:
        findings.append(
            f"{record['id']} (eksploratif): {record['actual_modality']} · {record['note']}"
        )

    return {
        "run": {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "base_url": args.base_url,
            "use_llm": args.use_llm,
            "scenario_count": len(records),
            "completed": len(ok),
            "failed": len(records) - len(ok),
            "health": health,
        },
        "summary": {
            "scored_scenarios": len(scored),
            "modality_accuracy": (
                round(modality_correct / len(scored), 4) if scored else None
            ),
            "switch_detection_accuracy": (
                round(switch_correct / len(scored), 4) if scored else None
            ),
            "acceptance_rate": round(accepted / len(ok), 4) if ok else None,
            "switch_rate": (
                round(
                    sum(1 for record in ok if record["actual_switch"]) / len(ok), 4
                )
                if ok
                else None
            ),
            "hitl_enforced": all(
                record["requires_user_confirmation"] is True for record in ok
            ),
            "decision_honored": sum(1 for record in ok if record["decision_honored"]),
            "schema_complete": all(not record["missing_fields"] for record in ok),
            "evaluation_log_written": sum(1 for record in ok if record["evaluation_log"]["id"]),
        },
        "context_extraction_accuracy": {
            field: {
                "count": len(values),
                "accuracy": round(sum(values) / len(values), 4) if values else None,
            }
            for field, values in field_totals.items()
        },
        "baselines": compute_baselines(scored),
        "confusion_matrix": dict(sorted(confusion.items())),
        "context_distribution": context_distribution,
        "latency_ms": {
            "recommend_client": latency_stats(
                [record["latency_ms"]["recommend_client"] for record in ok]
            ),
            "confirm_client": latency_stats(
                [record["latency_ms"]["confirm_client"] for record in ok]
            ),
            "stored_switching": latency_stats(
                [record["latency_ms"]["stored_switching"] for record in ok]
            ),
        },
        "media": {
            "audio_count": sum(1 for record in ok if record["media"]["has_audio"]),
            "video_count": sum(1 for record in ok if record["media"]["has_video"]),
            "fallback_count": sum(1 for record in ok if record["media"]["fallback"]),
            "voice_error_count": sum(
                1 for record in ok if record["media"]["voice_error"]
            ),
        },
        "findings": findings,
    }


def markdown_table(headers: list[str], rows: list[list[Any]]) -> str:
    head = "| " + " | ".join(headers) + " |"
    divider = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join([head, divider, *body])


def render_markdown(result: dict[str, Any]) -> str:
    analysis = result["analysis"]
    records = result["records"]
    summary = analysis["summary"]
    run = analysis["run"]
    health = run["health"]
    baselines = analysis.get("baselines") or {}
    scored_total = baselines.get("scored_scenarios") or sum(
        1 for record in records if record.get("expected_modality") is not None
    )

    def pct(value: float | None) -> str:
        return "—" if value is None else f"{value * 100:.1f}%"

    def switch_label(record: dict[str, Any]) -> str:
        if (
            record.get("actual_switch")
            and record.get("from_modality")
            and record.get("to_modality")
        ):
            return f"{record['from_modality']}→{record['to_modality']}"
        return "tetap" if record.get("status") == "ok" else "-"

    lines = [
        "# DISIAI — Hasil Evaluasi Tahap 5",
        "",
        f"- Waktu: `{run['timestamp_utc']}`",
        f"- Backend: `{run['base_url']}`",
        f"- Mode ekstraksi: `{run['use_llm']}`",
        f"- Model: `{health.get('llm_provider', '?')} / {health.get('llm_model', '?')}`",
        f"- Database: `{health.get('database_backend', '?')}`",
        f"- Skenario: {run['scenario_count']} ({run['completed']} selesai, {run['failed']} gagal)",
        "",
        "## Ringkasan metrik",
        "",
        markdown_table(
            ["Metrik", "Nilai"],
            [
                ["Akurasi rekomendasi (15 skenario ber-label)", pct(summary["modality_accuracy"])],
                ["Akurasi deteksi switch", pct(summary["switch_detection_accuracy"])],
                ["Akurasi ekstraksi intent", pct(analysis["context_extraction_accuracy"].get("intent", {}).get("accuracy"))],
                ["Akurasi ekstraksi urgency", pct(analysis["context_extraction_accuracy"].get("urgency", {}).get("accuracy"))],
                ["Akurasi ekstraksi situation", pct(analysis["context_extraction_accuracy"].get("situation", {}).get("accuracy"))],
                ["Tingkat penerimaan (accept)", pct(summary["acceptance_rate"])],
                ["HITL wajib dipatuhi", "Ya" if summary["hitl_enforced"] else "Tidak"],
                ["Keputusan user sesuai eksekusi", f"{summary['decision_honored']}/{run['completed']}"],
                ["Baris evaluation_log tersimpan", f"{summary['evaluation_log_written']}/{run['completed']}"],
            ],
        ),
        "",
        "## Perbandingan baseline statis",
        "",
        markdown_table(
            ["Sistem", "Akurasi modalitas", "Benar/Total"],
            [
                *[
                    [
                        item["label"],
                        pct(item["accuracy"]),
                        f"{item['correct']}/{item['total']}",
                    ]
                    for item in baselines.get("systems", [])
                ],
                [
                    "Adaptif DISIAI (run ini)",
                    pct(summary["modality_accuracy"]),
                    f"{sum(1 for record in records if record.get('modality_correct') is True)}"
                    f"/{scored_total}",
                ],
            ],
        ),
        "",
        "Catatan: baseline statis tidak memanggil engine dan dihitung dari label "
        "skenario ber-label yang sama, sehingga tidak memiliki latensi rekomendasi. "
        "Baseline \"pertahankan input\" tidak pernah mendeteksi switch, sehingga "
        "akurasi deteksi switch-nya "
        f"{pct(baselines.get('static_input_switch_accuracy'))}.",
        "",
        "## Latensi (ms)",
        "",
        markdown_table(
            ["Sumber", "n", "Min", "Rata-rata", "Median", "P95", "Maks"],
            [
                [
                    label,
                    stats["count"],
                    stats["min"],
                    stats["mean"],
                    stats["median"],
                    stats["p95"],
                    stats["max"],
                ]
                for label, stats in analysis["latency_ms"].items()
            ],
        ),
        "",
        "Catatan: `stored_switching` berasal dari kolom `switching_latency_ms` di `evaluation_log`; "
        "`recommend_client` dan `confirm_client` diukur dari sisi runner.",
        "",
        "## Matriks rekomendasi",
        "",
        markdown_table(
            ["Diharapkan → Aktual", "Jumlah"],
            [[key, value] for key, value in analysis["confusion_matrix"].items()],
        ),
        "",
        "## Detail skenario",
        "",
        markdown_table(
            ["ID", "Status", "Input", "Diharapkan", "Aktual", "Cocok", "Switch", "Keputusan", "Latensi log"],
            [
                [
                    record["id"],
                    record.get("status", "-"),
                    record.get("input_modality", "-"),
                    record.get("expected_modality") or "eksploratif",
                    record.get("actual_modality") or "-",
                    (
                        "—"
                        if record.get("modality_correct") is None
                        else "Ya" if record["modality_correct"] else "Tidak"
                    ),
                    switch_label(record),
                    record.get("decision", "-"),
                    (record.get("latency_ms") or {}).get("stored_switching", "-"),
                ]
                for record in records
            ],
        ),
        "",
        "## Temuan",
        "",
    ]
    lines.extend(f"- {finding}" for finding in analysis["findings"])
    if not analysis["findings"]:
        lines.append("- Tidak ada mismatch pada skenario ber-label.")
    lines.extend(
        [
            "",
            "## Media",
            "",
            markdown_table(
                ["Jenis", "Jumlah"],
                [[key, value] for key, value in analysis["media"].items()],
            ),
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    document = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    scenarios = document["scenarios"]

    if args.category:
        categories = {item.strip().lower() for item in args.category.split(",")}
        scenarios = [s for s in scenarios if s["category"].lower() in categories]
    if args.scenario:
        ids = {item.strip() for item in args.scenario.split(",") if item.strip()}
        scenarios = [s for s in scenarios if s["id"] in ids]
    if args.limit:
        scenarios = scenarios[: args.limit]
    if not scenarios:
        raise SystemExit("Tidak ada skenario yang cocok dengan filter.")

    health = request_json(args.base_url, "GET", "/health", None, args.timeout)
    run_id = uuid.uuid4().hex[:8]
    print(f"RUN_ID={run_id} SCENARIOS={len(scenarios)} MODEL={health.get('llm_model')}")

    records: list[dict[str, Any]] = []
    for index, scenario in enumerate(scenarios, start=1):
        try:
            record = run_scenario(
                scenario,
                base_url=args.base_url,
                use_llm=args.use_llm,
                timeout=args.timeout,
                run_id=run_id,
            )
        except Exception as exc:  # lanjutkan skenario berikutnya agar hasil tetap lengkap
            record = {
                "status": "error",
                "id": scenario["id"],
                "category": scenario["category"],
                "name": scenario["name"],
                "input_modality": scenario["input_modality"],
                "expected_modality": scenario.get("expected_modality"),
                "decision": scenario["decision"],
                "error": str(exc),
            }
        records.append(record)
        state = record["status"]
        actual = record.get("actual_modality", "-")
        expected = record.get("expected_modality") or "eksploratif"
        print(f"[{index:02d}/{len(scenarios)}] {record['id']}: {state} {expected}->{actual}")

    result = {"analysis": analyze(records, health, args), "records": records}
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = output_dir / f"results_{stamp}.json"
    md_path = output_dir / f"report_{stamp}.md"
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    report = render_markdown(result)
    for path in (json_path, output_dir / "latest.json"):
        path.write_text(payload, encoding="utf-8")
    for path in (md_path, output_dir / "latest.md"):
        path.write_text(report, encoding="utf-8")

    summary = result["analysis"]["summary"]
    print(f"RESULT_JSON={json_path}")
    print(f"RESULT_MD={md_path}")
    print(
        "SUMMARY="
        + json.dumps(
            {
                "accuracy": summary["modality_accuracy"],
                "switch_accuracy": summary["switch_detection_accuracy"],
                "acceptance": summary["acceptance_rate"],
                "hitl": summary["hitl_enforced"],
                "logs": summary["evaluation_log_written"],
            }
        )
    )


if __name__ == "__main__":
    main()
