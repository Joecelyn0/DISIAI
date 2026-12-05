"""Analisis usability testing DISIAI (stdlib only).

Membaca `tasks.csv` dan `sus.csv` dari folder data, lalu menulis ringkasan
Markdown dan JSON ke folder output.

Kolom yang diharapkan:

tasks.csv:
    participant_id, order, condition, task_id, expected_mode, mode_used,
    success, time_sec, switch_detected, decision, notes

sus.csv:
    participant_id, condition, q1..q10, preference, comment

Contoh:
    python analyze_usability.py --data-dir data --output-dir results
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from pathlib import Path

CONDITIONS = ("manual", "adaptive")


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"File tidak ditemukan: {path}")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        delimiter = ","
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;").delimiter
        except csv.Error:
            # Header saja atau format tidak lazim: pakai koma.
            pass
        return [dict(row) for row in csv.DictReader(handle, delimiter=delimiter)]


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _as_int(value: str | None) -> int | None:
    text = _clean(value)
    if text == "":
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def _as_float(value: str | None) -> float | None:
    text = _clean(value).replace(" ", "")
    if text == "":
        return None
    # Excel locale Indonesia dapat menulis desimal dengan koma.
    if text.count(",") == 1 and "." not in text:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def load_tasks(path: Path) -> list[dict]:
    rows: list[dict] = []
    for raw in _read_csv(path):
        participant = _clean(raw.get("participant_id"))
        condition = _clean(raw.get("condition")).lower()
        if not participant or condition not in CONDITIONS:
            continue
        rows.append(
            {
                "participant_id": participant,
                "order": _clean(raw.get("order")),
                "condition": condition,
                "task_id": _clean(raw.get("task_id")),
                "expected_mode": _clean(raw.get("expected_mode")).lower(),
                "mode_used": _clean(raw.get("mode_used")).lower(),
                "success": _as_int(raw.get("success")),
                "time_sec": _as_float(raw.get("time_sec")),
                "switch_detected": _as_int(raw.get("switch_detected")),
                "decision": _clean(raw.get("decision")).lower(),
                "notes": _clean(raw.get("notes")),
            }
        )
    return rows


def sus_score(answers: list[int]) -> float:
    total = 0
    for index, value in enumerate(answers, start=1):
        if index % 2 == 1:
            total += value - 1
        else:
            total += 5 - value
    return total * 2.5


def load_sus(path: Path) -> list[dict]:
    rows: list[dict] = []
    for raw in _read_csv(path):
        participant = _clean(raw.get("participant_id"))
        condition = _clean(raw.get("condition")).lower()
        if not participant or condition not in CONDITIONS:
            continue
        answers: list[int] = []
        for index in range(1, 11):
            value = _as_int(raw.get(f"q{index}"))
            answers.append(-1 if value is None else value)
        score = None
        if all(1 <= value <= 5 for value in answers):
            score = sus_score(answers)
        rows.append(
            {
                "participant_id": participant,
                "condition": condition,
                "answers": answers,
                "sus": score,
                "preference": _clean(raw.get("preference")).lower(),
                "comment": _clean(raw.get("comment")),
            }
        )
    return rows


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _sd(values: list[float]) -> float | None:
    return statistics.stdev(values) if len(values) >= 2 else None


def _fmt(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}".replace(".", ",")


def _pct(numerator: float, denominator: float) -> str:
    if denominator == 0:
        return "—"
    return f"{numerator / denominator * 100:.1f}%".replace(".", ",")


def normal_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def wilcoxon_signed_rank(diffs: list[float]) -> dict | None:
    """Wilcoxon signed-rank dua sisi, aproksimasi normal dengan koreksi tie."""
    nonzero = [d for d in diffs if abs(d) > 1e-12]
    n = len(nonzero)
    if n < 6:
        return None

    ranked = sorted(range(n), key=lambda i: abs(nonzero[i]))
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(abs(nonzero[ranked[j + 1]]) - abs(nonzero[ranked[i]])) < 1e-12:
            j += 1
        average = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[ranked[k]] = average
        i = j + 1

    w_plus = sum(rank for rank, diff in zip(ranks, nonzero) if diff > 0)
    mean = n * (n + 1) / 4.0
    variance = n * (n + 1) * (2 * n + 1) / 24.0

    tie_counts: dict[float, int] = {}
    for diff in nonzero:
        key = round(abs(diff), 12)
        tie_counts[key] = tie_counts.get(key, 0) + 1
    tie_correction = sum(t**3 - t for t in tie_counts.values() if t > 1) / 48.0
    variance -= tie_correction

    if variance <= 0:
        return None
    z = (w_plus - mean) / math.sqrt(variance)
    p_value = 2.0 * (1.0 - normal_cdf(abs(z)))
    return {
        "n": n,
        "w_plus": round(w_plus, 2),
        "z": round(z, 4),
        "p": round(p_value, 4),
        "note": "Aproksimasi normal, koreksi tie, dua sisi.",
    }


def summarize_tasks(rows: list[dict]) -> dict:
    summary: dict = {}
    for condition in CONDITIONS:
        subset = [r for r in rows if r["condition"] == condition]
        scored = [r for r in subset if r["success"] is not None]
        times = [r["time_sec"] for r in subset if r["time_sec"] is not None]
        summary[condition] = {
            "n_tasks": len(subset),
            "n_participants": len({r["participant_id"] for r in subset}),
            "success_count": sum(1 for r in scored if r["success"] == 1),
            "success_total": len(scored),
            "success_rate": (
                sum(1 for r in scored if r["success"] == 1) / len(scored)
                if scored
                else None
            ),
            "mean_time": _mean(times),
            "sd_time": _sd(times),
        }

    by_task: list[dict] = []
    task_keys = sorted(
        {(r["condition"], r["task_id"]) for r in rows},
        key=lambda pair: (CONDITIONS.index(pair[0]), pair[1]),
    )
    for condition, task_id in task_keys:
        subset = [
            r for r in rows if r["condition"] == condition and r["task_id"] == task_id
        ]
        scored = [r for r in subset if r["success"] is not None]
        times = [r["time_sec"] for r in subset if r["time_sec"] is not None]
        expected = subset[0]["expected_mode"] if subset else ""
        by_task.append(
            {
                "condition": condition,
                "task_id": task_id,
                "expected_mode": expected,
                "n": len(subset),
                "success_rate": (
                    sum(1 for r in scored if r["success"] == 1) / len(scored)
                    if scored
                    else None
                ),
                "mean_time": _mean(times),
            }
        )

    adaptive = [r for r in rows if r["condition"] == "adaptive"]
    decisions = [r for r in adaptive if r["decision"] in ("accept", "reject")]
    switch_acceptance = None
    if decisions:
        switch_acceptance = sum(1 for r in decisions if r["decision"] == "accept") / len(
            decisions
        )

    return {
        "conditions": summary,
        "by_task": by_task,
        "adaptive": {
            "n_decisions": len(decisions),
            "acceptance_rate": switch_acceptance,
            "switch_detected": sum(
                1 for r in adaptive if r["switch_detected"] == 1
            ),
        },
    }


def summarize_sus(rows: list[dict]) -> dict:
    summary: dict = {}
    for condition in CONDITIONS:
        scores = [
            r["sus"]
            for r in rows
            if r["condition"] == condition and r["sus"] is not None
        ]
        summary[condition] = {
            "n": len(scores),
            "mean": _mean(scores),
            "sd": _sd(scores),
            "scores": scores,
        }

    per_participant = {}
    for row in rows:
        if row["sus"] is None:
            continue
        per_participant.setdefault(row["participant_id"], {})[row["condition"]] = row["sus"]

    paired = [
        (pid, values["manual"], values["adaptive"])
        for pid, values in sorted(per_participant.items())
        if "manual" in values and "adaptive" in values
    ]

    differences = [adaptive - manual for _, manual, adaptive in paired]
    test = wilcoxon_signed_rank(differences) if differences else None

    # Preferensi dicatat sekali per responden, bukan sekali per baris SUS.
    participant_preference: dict[str, str] = {}
    for row in rows:
        if row["preference"] in ("manual", "adaptive", "netral"):
            participant_preference[row["participant_id"]] = row["preference"]

    preference: dict[str, int] = {}
    for value in participant_preference.values():
        preference[value] = preference.get(value, 0) + 1

    return {
        "conditions": summary,
        "paired": [
            {"participant_id": pid, "manual": manual, "adaptive": adaptive}
            for pid, manual, adaptive in paired
        ],
        "differences": differences,
        "mean_difference": _mean(differences),
        "wilcoxon": test,
        "preference": preference,
    }


def render_markdown(task_summary: dict, sus_summary: dict, meta: dict) -> str:
    lines: list[str] = []
    lines.append("# Hasil Usability Testing DISIAI")
    lines.append("")
    lines.append(f"Data: `{meta['tasks_file']}` dan `{meta['sus_file']}`.")
    lines.append("")
    lines.append("## 1. Task success dan waktu")
    lines.append("")
    lines.append("| Kondisi | Responden | Tugas | Success | Rata-rata waktu (detik) | SD waktu |")
    lines.append("|---|---|---|---|---|---|")

    for condition in CONDITIONS:
        item = task_summary["conditions"][condition]
        lines.append(
            "| {cond} | {n_part} | {n_task} | {succ} | {mean} | {sd} |".format(
                cond=condition,
                n_part=item["n_participants"],
                n_task=item["n_tasks"],
                succ=_pct(item["success_count"], item["success_total"]),
                mean=_fmt(item["mean_time"]),
                sd=_fmt(item["sd_time"]),
            )
        )

    lines.append("")
    lines.append("### Per tugas")
    lines.append("")
    lines.append("| Kondisi | Tugas | Mode harapan | n | Success | Rata-rata waktu (detik) |")
    lines.append("|---|---|---|---|---|---|")
    for item in task_summary["by_task"]:
        lines.append(
            "| {cond} | {task} | {mode} | {n} | {succ} | {mean} |".format(
                cond=item["condition"],
                task=item["task_id"],
                mode=item["expected_mode"] or "—",
                n=item["n"],
                succ=_pct(item["success_rate"], 1) if item["success_rate"] is not None else "—",
                mean=_fmt(item["mean_time"]),
            )
        )

    adaptive = task_summary["adaptive"]
    lines.append("")
    lines.append("## 2. Perilaku switch (kondisi adaptif)")
    lines.append("")
    lines.append("| Metrik | Nilai |")
    lines.append("|---|---|")
    lines.append(f"| Keputusan tercatat (accept/reject) | {adaptive['n_decisions']} |")
    lines.append(
        f"| Switch acceptance | {_pct(adaptive['acceptance_rate'], 1) if adaptive['acceptance_rate'] is not None else '—'} |"
    )
    lines.append(f"| Tugas dengan switch terdeteksi | {adaptive['switch_detected']} |")

    lines.append("")
    lines.append("## 3. SUS")
    lines.append("")
    lines.append("| Kondisi | n | Rata-rata | SD |")
    lines.append("|---|---|---|---|")
    for condition in CONDITIONS:
        item = sus_summary["conditions"][condition]
        lines.append(
            f"| {condition} | {item['n']} | {_fmt(item['mean'])} | {_fmt(item['sd'])} |"
        )

    lines.append("")
    if sus_summary["paired"]:
        lines.append("| Responden | Manual | Adaptif | Selisih |")
        lines.append("|---|---|---|---|")
        for item in sus_summary["paired"]:
            diff = item["adaptive"] - item["manual"]
            lines.append(
                f"| {item['participant_id']} | {_fmt(item['manual'])} | {_fmt(item['adaptive'])} | {_fmt(diff)} |"
            )
        lines.append("")
        lines.append(
            f"Rata-rata selisih (adaptif − manual): **{_fmt(sus_summary['mean_difference'])}** poin."
        )
        test = sus_summary["wilcoxon"]
        if test:
            lines.append("")
            lines.append(
                f"Wilcoxon signed-rank: n={test['n']}, W+={test['w_plus']}, "
                f"z={test['z']}, p={test['p']}. {test['note']}"
            )
        else:
            lines.append("")
            lines.append(
                "Uji Wilcoxon tidak dilaporkan: pasangan valid < 6, "
                "sehingga hasil bersifat deskriptif."
            )
    else:
        lines.append("Belum ada pasangan responden yang mengisi SUS pada kedua kondisi.")

    lines.append("")
    lines.append("## 4. Preferensi")
    lines.append("")
    if sus_summary["preference"]:
        lines.append("| Pilihan | Jumlah |")
        lines.append("|---|---|")
        for key in ("adaptive", "manual", "netral"):
            if key in sus_summary["preference"]:
                lines.append(f"| {key} | {sus_summary['preference'][key]} |")
    else:
        lines.append("Belum ada data preferensi.")

    lines.append("")
    lines.append("## 5. Catatan")
    lines.append("")
    lines.append("- Angka di atas dihitung otomatis dari CSV; jangan diedit manual.")
    lines.append("- Jika responden < 5, laporkan sebagai pilot.")
    lines.append("- SUS bukan ukuran akurasi engine; akurasi ada di `docs/performa-usability.md`.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Analisis usability testing DISIAI")
    parser.add_argument("--data-dir", default="data", help="Folder berisi tasks.csv dan sus.csv")
    parser.add_argument("--output-dir", default="results", help="Folder output")
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    data_dir = Path(args.data_dir)
    output_dir = Path(args.output_dir)

    tasks_file = data_dir / "tasks.csv"
    sus_file = data_dir / "sus.csv"

    missing = [path for path in (tasks_file, sus_file) if not path.exists()]
    if missing:
        print("Data belum siap. File berikut tidak ditemukan:")
        for path in missing:
            print(f"  - {path}")
        print("")
        print("Buat dari template, lalu isi dengan data sesi nyata:")
        print(r"  Copy-Item templates\tasks_template.csv data\tasks.csv")
        print(r"  Copy-Item templates\sus_template.csv data\sus.csv")
        print("")
        print("Tidak ada angka usability sebelum data diisi.")
        return 1

    tasks = load_tasks(tasks_file)
    sus = load_sus(sus_file)

    if not tasks and not sus:
        print("Tidak ada baris data. Isi tasks.csv dan sus.csv terlebih dahulu.")
        return 1

    task_summary = summarize_tasks(tasks)
    sus_summary = summarize_sus(sus)
    meta = {
        "tasks_file": str(tasks_file).replace("\\", "/"),
        "sus_file": str(sus_file).replace("\\", "/"),
        "task_rows": len(tasks),
        "sus_rows": len(sus),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    result = {
        "meta": meta,
        "tasks": task_summary,
        "sus": sus_summary,
    }
    (output_dir / "latest.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (output_dir / "latest.md").write_text(
        render_markdown(task_summary, sus_summary, meta), encoding="utf-8"
    )

    print(f"Tugas: {len(tasks)} baris, SUS: {len(sus)} baris")
    print(f"Output: {output_dir / 'latest.md'} dan {output_dir / 'latest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
