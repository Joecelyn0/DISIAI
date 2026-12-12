"""Interaction quality: satisfaction assessment and automatic escalation.

Revisi bimbingan 3 meminta sistem berinisiatif mengubah model komunikasi saat
interaksi dinilai kurang memuaskan. Modul ini menilai jawaban asisten sebelumnya
terhadap pesan pengguna berikutnya, lalu menaikkan modalitas satu tingkat
(text -> voice -> avatar) setelah pola tidak memuaskan terjadi berulang.

Penilaian utama memakai Qwen (same model as the context extractor). A
deterministic lexicon fallback keeps the path usable when Ollama is offline and
makes the behaviour reproducible in tests (`use_llm=false`).
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from config import settings
from engine import Bandwidth, Modality, next_escalation_modality
from handlers import text_qwen
from memory import get_interaction_state, get_messages, save_interaction_state

SatisfactionLabel = Literal["satisfied", "neutral", "dissatisfied"]


class SatisfactionAssessment(BaseModel):
    label: SatisfactionLabel
    score: float
    source: str
    reason: str
    signals: list[str] = Field(default_factory=list)


# Frasa ketidakpuasan yang umum dalam percakapan bahasa Indonesia. Frasa
# dipakai sebagai fallback deterministik, bukan satu-satunya jalur.
_DISSATISFIED_PATTERNS: tuple[str, ...] = (
    r"\bbukan itu\b",
    r"\bbukan maksud(?:ku|saya|nya)?\b",
    r"\bmaksud(?:ku|saya)? (?:bukan|beda)\b",
    r"\bsalah(?: paham| jawab| jelas)?\b",
    r"\bkeliru\b",
    r"\bnggak (?:ngerti|mengerti|jelas|nyambung|membantu)\b",
    r"\btidak (?:mengerti|jelas|nyambung|membantu|sesuai|relevan)\b",
    r"\bkurang (?:jelas|tepat|membantu|sesuai)\b",
    r"\bbelum (?:menjawab|tepat|sesuai)\b",
    r"\bulang(?:i|kan)?\b",
    r"\bcoba (?:lagi|jelaskan)\b",
    r"\bjawaban(?:mu|nya)? (?:salah|aneh|muter|nggak)\b",
    r"\bngulang(?:-ngulang)?\b",
    r"\bsama (?:aja|saja)\b",
    r"\btidak sesuai\b",
    r"\bgagal\b",
    r"\berror\b",
    r"\bjelek\b",
    r"\bburuk\b",
    r"\blambat\b",
    r"\bribet\b",
    r"\bmuter\b",
    r"\bbingung\b",
    r"\bfrustrasi\b",
    r"\bkesal\b",
    r"\bcapek\b",
)

_SATISFIED_PATTERNS: tuple[str, ...] = (
    r"\bmakasih\b",
    r"\bterima kasih\b",
    r"\bthanks?\b",
    r"\bmembantu\b",
    r"\bjelas\b",
    r"\bcocok\b",
    r"\bpas\b",
    r"\bsip\b",
    r"\bmantap\b",
    r"\bbagus\b",
    r"\bkeren\b",
    r"\bpaham\b",
    r"\bmengerti\b",
    r"\bsesuai\b",
)


def _hits(patterns: tuple[str, ...], text: str) -> list[str]:
    lowered = text.lower()
    found: set[str] = set()
    for pattern in patterns:
        for match in re.finditer(pattern, lowered):
            found.add(match.group(0).strip())
    return sorted(found)


def assess_satisfaction_heuristic(
    user_text: str, *, previous_answer: str | None
) -> SatisfactionAssessment:
    """Deterministic fallback when Qwen is unavailable or disabled."""
    if not previous_answer:
        return SatisfactionAssessment(
            label="neutral",
            score=0.5,
            source="none",
            reason="Belum ada jawaban asisten sebelumnya untuk dinilai.",
            signals=[],
        )

    dissatisfied = _hits(_DISSATISFIED_PATTERNS, user_text)
    satisfied = _hits(_SATISFIED_PATTERNS, user_text)

    score = 0.5
    score -= 0.18 * len(dissatisfied)
    score += 0.18 * len(satisfied)
    if dissatisfied and "?" in user_text:
        score -= 0.05
    score = round(min(1.0, max(0.0, score)), 2)

    if score <= 0.35:
        label: SatisfactionLabel = "dissatisfied"
        reason = "Pesan pengguna memuat penanda ketidakpuasan terhadap jawaban sebelumnya."
    elif score >= 0.65:
        label = "satisfied"
        reason = "Pesan pengguna memuat penanda kepuasan/terima kasih."
    else:
        label = "neutral"
        reason = "Tidak ada penanda kepuasan atau ketidakpuasan yang cukup kuat."

    signals = [f"lexicon:dissatisfied:{item}" for item in dissatisfied]
    signals += [f"lexicon:satisfied:{item}" for item in satisfied]
    return SatisfactionAssessment(
        label=label,
        score=score,
        source="heuristic",
        reason=reason,
        signals=signals,
    )


def _parse_json_object(raw: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Classifier did not return a JSON object")
    return parsed


def _assess_with_llm(
    user_text: str, *, previous_answer: str, modality: Modality
) -> SatisfactionAssessment | None:
    if not text_qwen.is_available(timeout=1.0):
        return None

    prompt = (
        "Nilai kualitas interaksi pengguna dengan asisten DISIAI.\n"
        f"Modalitas jawaban sebelumnya: {modality.value}\n"
        "Jawaban asisten sebelumnya (boleh dipotong):\n"
        f'"""{(previous_answer or "")[:1200]}"""\n\n'
        "Pesan baru pengguna:\n"
        f'"""{user_text[:800]}"""\n\n'
        "Tentukan apakah pesan baru menunjukkan kepuasan terhadap jawaban itu.\n"
        "Label:\n"
        "- satisfied: berterima kasih, menyatakan jelas/membantu/cocok, atau melanjutkan tanpa koreksi.\n"
        "- neutral: pertanyaan lanjutan biasa, topik baru, atau tidak ada sinyal jelas.\n"
        "- dissatisfied: menyatakan salah/bukan itu/kurang jelas/tidak membantu, meminta ulang, frustrasi, atau mengeluh lambat/berbelit.\n"
        "score adalah tingkat kepuasan 0.00-1.00 (0 = sangat tidak puas, 1 = sangat puas).\n"
        "Balas HANYA JSON valid: "
        '{"label": "satisfied|neutral|dissatisfied", "score": 0.0, '
        '"reason": "alasan singkat", "signals": ["frasa atau pola yang mendukung"]}'
    )
    try:
        raw = text_qwen.chat_completion(
            [
                {
                    "role": "system",
                    "content": (
                        "Kamu adalah penilai kualitas interaksi yang konsisten dan "
                        "tidak mengarang sinyal. Balas hanya dengan JSON valid."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=256,
        )
        result = _parse_json_object(raw)
        label = str(result.get("label", "")).strip().lower()
        if label not in ("satisfied", "neutral", "dissatisfied"):
            raise ValueError("Label kepuasan tidak valid")
        score = float(result.get("score", 0.5))
        score = round(min(1.0, max(0.0, score)), 2)
        signals = result.get("signals", [])
        if not isinstance(signals, list):
            signals = []
        return SatisfactionAssessment(
            label=label,  # type: ignore[arg-type]
            score=score,
            source="llm",
            reason=str(result.get("reason", "")).strip()
            or "Penilaian Qwen tanpa alasan eksplisit.",
            signals=[f"llm:{item}" for item in signals if isinstance(item, str)][:8],
        )
    except (RuntimeError, ValueError, TypeError, json.JSONDecodeError):
        return None


def assess_satisfaction(
    user_text: str,
    *,
    previous_answer: str | None,
    modality: Modality,
    use_llm: bool | None = None,
) -> SatisfactionAssessment:
    """Assess the user's reaction to the previous assistant answer."""
    if not previous_answer:
        return assess_satisfaction_heuristic(user_text, previous_answer=None)

    enable_llm = settings.interaction_use_llm if use_llm is None else use_llm
    if enable_llm:
        assessment = _assess_with_llm(
            user_text, previous_answer=previous_answer, modality=modality
        )
        if assessment is not None:
            return assessment

    assessment = assess_satisfaction_heuristic(
        user_text, previous_answer=previous_answer
    )
    if enable_llm:
        assessment.signals.append("fallback:llm_unavailable_or_invalid")
    return assessment


def _last_assistant_answer(conversation_id: str) -> str | None:
    for message in reversed(get_messages(conversation_id, limit=12)):
        if message.get("role") == "assistant":
            return str(message.get("content", ""))
    return None


def evaluate_interaction(
    conversation_id: str,
    *,
    user_text: str,
    current_modality: Modality,
    use_llm: bool | None = None,
    bandwidth: Bandwidth = Bandwidth.UNKNOWN,
    previous_answer: str | None = None,
) -> dict[str, Any]:
    """Score the previous answer, update the streak, and escalate if needed.

    Returns a JSON-ready dict consumed by `/recommend`. The escalation is an
    explicit, auditable exception to the normal HITL gate: it only fires after
    `interaction_dissatisfaction_threshold` consecutive dissatisfied turns.
    """
    if previous_answer is None:
        previous_answer = _last_assistant_answer(conversation_id)

    assessment = assess_satisfaction(
        user_text,
        previous_answer=previous_answer,
        modality=current_modality,
        use_llm=use_llm,
    )

    state = get_interaction_state(conversation_id)
    streak = int(state.get("dissatisfaction_streak", 0)) if state else 0
    if assessment.label == "dissatisfied":
        streak += 1
    elif assessment.label == "satisfied":
        streak = 0
    # neutral: pertahankan streak. Pengguna yang tidak memberi sinyal jelas
    # tidak dihitung sebagai kegagalan baru, tetapi juga tidak menghapus pola.

    threshold = max(1, int(settings.interaction_dissatisfaction_threshold))
    auto_switch: dict[str, Any] | None = None
    state_modality = current_modality
    trigger_streak = streak

    if (
        previous_answer
        and settings.interaction_auto_switch_enabled
        and streak >= threshold
    ):
        target = next_escalation_modality(
            current_modality, text=user_text, bandwidth=bandwidth
        )
        if target != current_modality:
            auto_switch = {
                "applied": True,
                "from_modality": current_modality.value,
                "to_modality": target.value,
                "reason": (
                    f"Sistem menilai {trigger_streak} respons berturut-turut tidak "
                    f"memuaskan pada mode {current_modality.value}. DISIAI naik ke "
                    f"{target.value} secara otomatis; keputusan ini dicatat dan "
                    "dapat diurungkan."
                ),
                "threshold": threshold,
                "trigger_streak": trigger_streak,
                "undo_available": True,
                "mode": "automatic_after_threshold",
            }
            state_modality = target
            streak = 0

    save_interaction_state(
        conversation_id=conversation_id,
        modality=state_modality.value,
        dissatisfaction_streak=streak,
        last_label=assessment.label,
        last_score=assessment.score,
        last_reason=assessment.reason,
    )

    return {
        "assessed": bool(previous_answer),
        "satisfaction": assessment.model_dump(mode="json"),
        "dissatisfaction_streak": streak,
        "trigger_streak": trigger_streak,
        "threshold": threshold,
        "auto_switch_enabled": bool(settings.interaction_auto_switch_enabled),
        "auto_switch": auto_switch,
        "state_modality": state_modality.value,
    }
