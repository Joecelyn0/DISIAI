#!/usr/bin/env python3
"""Runner evaluasi jalur eskalasi otomatis DISIAI (revisi bimbingan 3).

Runner ini hanya memakai API publik backend. Ia membangun percakapan sintetis
yang sengaja tidak memuaskan, lalu memeriksa bahwa:

1. classifier kepuasan memberi label dan streak yang konsisten;
2. auto-switch tidak terjadi sebelum ambang (default 5);
3. pada turn kelima sistem naik satu tingkat (text -> voice);
4. respons auto-switch tidak meminta konfirmasi HITL, tetapi tetap tercatat;
5. `/interaction/undo` mengembalikan modalitas sebelumnya;
6. `satisfied` mereset streak sehingga lima ketidakpuasan harus berturut-turut;
7. negasi "jangan pakai suara" melewati voice dan langsung ke avatar.

Jalankan dari root repo saat backend aktif:

    python evaluation/run_escalation.py --use-llm false

`--use-llm false` memakai fallback leksikon deterministik agar hasil dapat
direproduksi tanpa Ollama. `--use-llm server` mengikuti `.env` backend.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"

DISSATISFIED_MESSAGES = (
    "Bukan itu, jawabannya kurang jelas dan tidak membantu.",
    "Salah, itu bukan maksud saya. Coba jelaskan ulang.",
    "Jawabanmu muter dan terlalu ribet.",
    "Belum menjawab pertanyaan saya, ulangi.",
    "Tidak sesuai, jawabannya masih salah.",
)
SATISFIED_MESSAGE = "Terima kasih, penjelasannya sudah jelas dan membantu."
INITIAL_MESSAGE = (
    "Tolong jelaskan materi ini secara singkat dan berikan contoh yang mudah "
    "dipahami."
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument(
        "--use-llm",
        choices=["server", "true", "false"],
        default="false",
        help="Mode classifier kepuasan. Default false agar deterministik.",
    )
    parser.add_argument("--bandwidth", default="high")
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument(
        "--output-dir",
        default=str(RESULTS),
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


def active_modality(recommendation: dict[str, Any], fallback: str) -> str:
    auto = recommendation.get("auto_switch") or {}
    if auto.get("applied"):
        return str(auto.get("to_modality") or fallback)
    return str(recommendation.get("active_modality") or fallback)


def run_turn(
    *,
    base_url: str,
    conversation_id: str,
    text: str,
    modality: str,
    bandwidth: str,
    use_llm: str,
    timeout: float,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "conversation_id": conversation_id,
        "text": text,
        "input_modality": modality,
        "bandwidth": bandwidth,
    }
    if use_llm != "server":
        payload["use_llm"] = use_llm == "true"

    started = time.perf_counter()
    recommendation = request_json(
        base_url, "POST", "/recommend", payload, timeout
    )
    recommend_ms = int((time.perf_counter() - started) * 1000)

    target = active_modality(recommendation, modality)
    started = time.perf_counter()
    confirmation = request_json(
        base_url,
        "POST",
        "/confirm",
        {
            "conversation_id": conversation_id,
            "message_id": recommendation["message_id"],
            "decision": "accept",
            "target_modality": target,
        },
        timeout,
    )
    confirm_ms = int((time.perf_counter() - started) * 1000)

    query = urllib.parse.urlencode(
        {"conversation_id": conversation_id, "limit": 1}
    )
    logs = request_json(
        base_url, "GET", f"/evaluations?{query}", None, timeout
    ).get("logs", [])
    stored = logs[0] if logs else {}

    interaction = recommendation.get("interaction") or {}
    satisfaction = interaction.get("satisfaction") or {}
    auto = recommendation.get("auto_switch") or {}

    return {
        "text": text,
        "input_modality": modality,
        "target_modality": target,
        "active_modality": confirmation.get("active_modality"),
        "satisfaction": {
            "label": satisfaction.get("label"),
            "score": satisfaction.get("score"),
            "source": satisfaction.get("source"),
            "reason": satisfaction.get("reason"),
        },
        "streak": interaction.get("dissatisfaction_streak"),
        "threshold": interaction.get("threshold"),
        "requires_user_confirmation": recommendation.get(
            "requires_user_confirmation"
        ),
        "auto_switch": auto or None,
        "evaluation_log": {
            "id": stored.get("id"),
            "from_modality": stored.get("from_modality"),
            "to_modality": stored.get("to_modality"),
            "modality_switch_detected": stored.get("modality_switch_detected"),
        },
        "latency_ms": {
            "recommend_client": recommend_ms,
            "confirm_client": confirm_ms,
        },
    }


def run_case(
    *,
    case_id: str,
    description: str,
    messages: list[str],
    expect_switch: bool,
    expected_to: str | None,
    expected_switch_turn: int | None,
    base_url: str,
    bandwidth: str,
    use_llm: str,
    timeout: float,
    undo_after: bool = False,
) -> dict[str, Any]:
    conversation_id = f"esc-{case_id}-{uuid.uuid4().hex[:8]}"
    turns: list[dict[str, Any]] = []
    modality = "text"
    initial = run_turn(
        base_url=base_url,
        conversation_id=conversation_id,
        text=INITIAL_MESSAGE,
        modality=modality,
        bandwidth=bandwidth,
        use_llm=use_llm,
        timeout=timeout,
    )
    turns.append({"turn": 0, "phase": "initial", **initial})

    switch_turns: list[int] = []
    for index, text in enumerate(messages, start=1):
        turn = run_turn(
            base_url=base_url,
            conversation_id=conversation_id,
            text=text,
            modality=modality,
            bandwidth=bandwidth,
            use_llm=use_llm,
            timeout=timeout,
        )
        turns.append({"turn": index, "phase": "probe", **turn})
        if (turn.get("auto_switch") or {}).get("applied"):
            switch_turns.append(index)
        modality = str(turn.get("active_modality") or modality)

    first_switch = switch_turns[0] if switch_turns else None
    switched = first_switch is not None
    switch_details = (
        turns[first_switch].get("auto_switch") if first_switch is not None else None
    )
    actual_to = (switch_details or {}).get("to_modality") if switch_details else None

    checks: dict[str, bool] = {
        "switch_behaviour_matches": switched == expect_switch,
        "switch_turn_matches": (
            first_switch == expected_switch_turn
            if expect_switch
            else first_switch is None
        ),
        "target_matches": (
            actual_to == expected_to if expect_switch else actual_to is None
        ),
        "hitl_before_switch": all(
            turn["requires_user_confirmation"] is True
            for turn in turns
            if turn["turn"] < (expected_switch_turn or 10**6)
            and not (turn.get("auto_switch") or {}).get("applied")
        ),
        "switch_skips_hitl": (
            turns[first_switch]["requires_user_confirmation"] is False
            if first_switch is not None
            else True
        ),
        "switch_logged": (
            bool((turns[first_switch].get("evaluation_log") or {}).get("id"))
            and (turns[first_switch].get("evaluation_log") or {}).get(
                "from_modality"
            )
            == (switch_details or {}).get("from_modality")
            and (turns[first_switch].get("evaluation_log") or {}).get(
                "to_modality"
            )
            == (switch_details or {}).get("to_modality")
            if first_switch is not None
            else True
        ),
    }

    undo: dict[str, Any] | None = None
    if undo_after and switched:
        undo = request_json(
            base_url,
            "POST",
            "/interaction/undo",
            {"conversation_id": conversation_id, "to_modality": "text"},
            timeout,
        )
        state = request_json(
            base_url,
            "GET",
            f"/interaction/state?{urllib.parse.urlencode({'conversation_id': conversation_id})}",
            None,
            timeout,
        )
        undo_state = (state.get("state") or {}).get("modality")
        checks["undo_restores_modality"] = (
            undo.get("active_modality") == "text" and undo_state == "text"
        )
        undo = {"response": undo, "state_modality": undo_state}

    return {
        "id": case_id,
        "description": description,
        "conversation_id": conversation_id,
        "messages": messages,
        "expected": {
            "switch": expect_switch,
            "to_modality": expected_to,
            "switch_turn": expected_switch_turn,
        },
        "observed": {
            "switch": switched,
            "switch_turns": switch_turns,
            "to_modality": actual_to,
        },
        "checks": checks,
        "passed": all(checks.values()),
        "turns": turns,
        "undo": undo,
    }


def analyze(cases: list[dict[str, Any]], health: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    passed = sum(1 for case in cases if case["passed"])
    switch_turns = [
        case["observed"]["switch_turns"][0]
        for case in cases
        if case["observed"]["switch"] and case["observed"]["switch_turns"]
    ]
    sources = sorted(
        {
            turn["satisfaction"]["source"]
            for case in cases
            for turn in case["turns"]
            if turn["satisfaction"]["source"]
        }
    )
    return {
        "run": {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "base_url": args.base_url,
            "use_llm": args.use_llm,
            "bandwidth": args.bandwidth,
            "health": health,
        },
        "summary": {
            "cases_total": len(cases),
            "cases_passed": passed,
            "switch_turns": switch_turns,
            "satisfaction_sources": sources,
            "auto_switch_threshold": health.get(
                "interaction_dissatisfaction_threshold"
            ),
            "auto_switch_enabled": health.get("interaction_auto_switch_enabled"),
        },
        "cases": cases,
    }


def render_markdown(result: dict[str, Any]) -> str:
    summary = result["summary"]
    run = result["run"]
    lines = [
        "# DISIAI - Hasil Evaluasi Eskalasi Otomatis",
        "",
        f"- Waktu: `{run['timestamp_utc']}`",
        f"- Backend: `{run['base_url']}`",
        f"- Mode classifier: `{run['use_llm']}`",
        f"- Database: `{run['health'].get('database_backend', '?')}`",
        f"- Ambang: {summary.get('auto_switch_threshold')} respons tidak memuaskan",
        f"- Sumber penilaian: {', '.join(summary.get('satisfaction_sources') or []) or '-'}",
        "",
        "## Ringkasan",
        "",
        "| Metrik | Nilai |",
        "| --- | --- |",
        f"| Kasus lulus | {summary['cases_passed']}/{summary['cases_total']} |",
        f"| Turn auto-switch | {summary['switch_turns'] or '-'} |",
        "",
        "## Kasus",
        "",
        "| Kasus | Switch diamati | Target | Turn | Lulus |",
        "| --- | --- | --- | --- | --- |",
    ]
    for case in result["cases"]:
        observed = case["observed"]
        lines.append(
            "| {id} | {switch} | {target} | {turn} | {passed} |".format(
                id=case["id"],
                switch="ya" if observed["switch"] else "tidak",
                target=observed["to_modality"] or "-",
                turn=observed["switch_turns"][0]
                if observed["switch_turns"]
                else "-",
                passed="ya" if case["passed"] else "tidak",
            )
        )

    lines += ["", "## Detail turn", ""]
    for case in result["cases"]:
        lines += [
            f"### {case['id']}",
            "",
            case["description"],
            "",
            "| Turn | Label | Streak | Auto-switch | Target | HITL |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for turn in case["turns"]:
            auto = turn.get("auto_switch") or {}
            lines.append(
                "| {turn} | {label} | {streak} | {auto} | {target} | {hitl} |".format(
                    turn=turn["turn"],
                    label=turn["satisfaction"]["label"] or "-",
                    streak=turn.get("streak"),
                    auto=(
                        f"{auto.get('from_modality')}->{auto.get('to_modality')}"
                        if auto.get("applied")
                        else "-"
                    ),
                    target=turn.get("active_modality") or "-",
                    hitl="ya" if turn.get("requires_user_confirmation") else "tidak",
                )
            )
        if case.get("undo"):
            lines.append("")
            lines.append(
                "Undo: `{response}` state=`{state}`".format(
                    response=case["undo"]["response"].get("message"),
                    state=case["undo"].get("state_modality"),
                )
            )
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    health = request_json(args.base_url, "GET", "/health", None, args.timeout)

    cases = [
        run_case(
            case_id="text_to_voice",
            description=(
                "Lima respons tidak memuaskan berturut-turut pada mode text "
                "harus memicu auto-switch ke voice pada turn kelima, mencatat "
                "evaluation_log, dan dapat diurungkan."
            ),
            messages=list(DISSATISFIED_MESSAGES),
            expect_switch=True,
            expected_to="voice",
            expected_switch_turn=5,
            base_url=args.base_url,
            bandwidth=args.bandwidth,
            use_llm=args.use_llm,
            timeout=args.timeout,
            undo_after=True,
        ),
        run_case(
            case_id="satisfied_resets_streak",
            description=(
                "Tiga ketidakpuasan, satu kepuasan, lalu tiga ketidakpuasan "
                "tidak boleh memicu switch karena streak direset oleh kepuasan."
            ),
            messages=[
                *DISSATISFIED_MESSAGES[:3],
                SATISFIED_MESSAGE,
                *DISSATISFIED_MESSAGES[:3],
            ],
            expect_switch=False,
            expected_to=None,
            expected_switch_turn=None,
            base_url=args.base_url,
            bandwidth=args.bandwidth,
            use_llm=args.use_llm,
            timeout=args.timeout,
        ),
        run_case(
            case_id="negation_skips_voice",
            description=(
                "Lima ketidakpuasan yang sekaligus menegasikan suara harus "
                "melewati voice dan naik ke avatar pada bandwidth tinggi."
            ),
            messages=[
                "Bukan itu, jangan pakai suara, jawabannya kurang jelas.",
                "Salah, jangan pakai suara, coba jelaskan ulang.",
                "Jawabanmu muter, jangan pakai suara, terlalu ribet.",
                "Belum menjawab, jangan pakai suara, ulangi.",
                "Tidak sesuai, jangan pakai suara, masih salah.",
            ],
            expect_switch=True,
            expected_to="avatar",
            expected_switch_turn=5,
            base_url=args.base_url,
            bandwidth="high",
            use_llm=args.use_llm,
            timeout=args.timeout,
        ),
    ]

    result = analyze(cases, health, args)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    payload = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    (output_dir / f"escalation_{stamp}.json").write_text(payload, encoding="utf-8")
    (output_dir / "escalation_latest.json").write_text(payload, encoding="utf-8")
    report = render_markdown(result) + "\n"
    (output_dir / f"escalation_{stamp}.md").write_text(report, encoding="utf-8")
    (output_dir / "escalation_latest.md").write_text(report, encoding="utf-8")

    summary = result["summary"]
    print(
        f"Escalation cases: {summary['cases_passed']}/{summary['cases_total']} passed; "
        f"switch turns={summary['switch_turns']}; "
        f"sources={summary['satisfaction_sources']}"
    )
    print(f"Hasil: {output_dir / 'escalation_latest.md'}")
    return 0 if summary["cases_passed"] == summary["cases_total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
