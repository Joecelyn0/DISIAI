"""Implicit context extraction: intent, urgency, situation, preference.

Uses Qwen 2.5 when Ollama is reachable and falls back to deterministic
keyword heuristics so the middleware still works during early development.
"""

import re
from typing import Any

from config import settings
from engine import Bandwidth, DetectedContext, Intent, Modality, Situation, Urgency
from handlers import text_qwen

TECHNICAL_PATTERNS = (
    r"\banalisis|\banalisa|\bteknis|\bkode|\bcoding|\bdebug|\balgoritma|\bdatabase|\bquery|"
    r"\barsitektur|\bsistem|\blaporan|\bdokumen|\bpanjang|\bbandingkan|\bevaluasi|\boptimasi"
)
INTERPERSONAL_PATTERNS = (
    r"\bwawancara|\binterview|\bkonsultasi|\brefleksi|\breflektif|\bcurhat|\btatap muka|"
    r"\bsimulasi|\bperan|\brole.?play|\bterapi|\bbimbingan"
)
URGENT_PATTERNS = (
    r"\bsegera|\bmendesak|\bburuan|\bcepat|\burgent|\basap|"
    r"\bharus sekarang|\blangsung saja"
)
HANDS_FREE_PATTERNS = (
    r"\bhands?.?free|\bsibuk mengetik|\bmenyetir|\bnyetir|\bmasak|\bolahraga|\bsedang jalan|"
    r"\btangan penuh|\btidak bisa mengetik|\bbukan di depan laptop"
)
PUBLIC_PATTERNS = (
    r"\bpublik|\btempat umum|\bruang publik|\bdi kantor|\bdi depan (?:banyak )?orang|"
    r"\bbanyak orang|\borang lain|\bprivasi"
)
PRIVATE_PATTERNS = (
    r"\bprivat|\bpribadi|\bsendiri|\bruang sendiri|\btidak ada orang"
)


def _matches(pattern: str, text: str) -> list[str]:
    return sorted(set(re.findall(pattern, text, flags=re.IGNORECASE)))


def _normalize_bandwidth(value: str | None) -> Bandwidth:
    """Normalize browser/network hints into the Bandwidth enum."""
    raw = (value or "").strip().lower()
    aliases = {
        "slow-2g": Bandwidth.LOW,
        "2g": Bandwidth.LOW,
        "low": Bandwidth.LOW,
        "3g": Bandwidth.MEDIUM,
        "medium": Bandwidth.MEDIUM,
        "4g": Bandwidth.HIGH,
        "5g": Bandwidth.HIGH,
        "high": Bandwidth.HIGH,
    }
    return aliases.get(raw, Bandwidth.UNKNOWN)


def _heuristic(text: str, bandwidth: Bandwidth) -> dict[str, Any]:
    lowered = text.lower()
    signals: list[str] = []
    if bandwidth != Bandwidth.UNKNOWN:
        signals.append(f"bandwidth:{bandwidth.value}")

    interpersonal = _matches(INTERPERSONAL_PATTERNS, lowered)
    technical = _matches(TECHNICAL_PATTERNS, lowered)
    urgent = _matches(URGENT_PATTERNS, lowered)
    hands_free = _matches(HANDS_FREE_PATTERNS, lowered)
    public = _matches(PUBLIC_PATTERNS, lowered)
    private = _matches(PRIVATE_PATTERNS, lowered)

    if interpersonal:
        intent = Intent.INTERPERSONAL
        signals.extend(f"interpersonal:{word}" for word in interpersonal)
    elif technical:
        intent = Intent.TECHNICAL
        signals.extend(f"teknis:{word}" for word in technical)
    elif "?" in text and len(text) <= 160:
        intent = Intent.QUICK_QUESTION
        signals.append("pertanyaan singkat")
    else:
        intent = Intent.QUICK_QUESTION if len(text) <= 80 else Intent.TECHNICAL
        signals.append("default dari panjang pesan")

    if urgent:
        urgency = Urgency.HIGH
        signals.extend(f"urgent:{word}" for word in urgent)
    elif any(word in lowered for word in ("nanti", "sebentar", "kalau sempat")):
        urgency = Urgency.MEDIUM
        signals.append("urgensi sedang")
    else:
        urgency = Urgency.LOW

    if hands_free:
        situation = Situation.HANDS_FREE
        signals.extend(f"hands_free:{word}" for word in hands_free)
    elif public:
        situation = Situation.PUBLIC
        signals.extend(f"publik:{word}" for word in public)
    elif private:
        situation = Situation.PRIVATE
        signals.extend(f"privat:{word}" for word in private)
    else:
        # Tidak ada petunjuk situasi: jangan mengarang "private".
        situation = Situation.UNKNOWN

    return {
        "intent": intent,
        "urgency": urgency,
        "situation": situation,
        "bandwidth": bandwidth,
        "signals": signals,
    }


def _has_signal(signals: list[str], prefix: str) -> bool:
    return any(str(signal).startswith(prefix) for signal in signals)


def _apply_guardrails(
    llm_result: dict[str, Any], heuristic: dict[str, Any]
) -> dict[str, Any]:
    """Let explicit keyword signals override weak LLM inference.

    Qwen 3B sometimes invents a situation/intent that has no textual evidence
    (e.g. "public" without any public-space cue). The SRS rules are meant to be
    auditable, so an explicit cue in the message wins over a fuzzy LLM label.
    """
    signals = list(llm_result.get("signals", []))
    intent = llm_result["intent"]
    situation = llm_result["situation"]
    urgency = llm_result["urgency"]

    heuristic_signals = heuristic["signals"]
    hands_free = _has_signal(heuristic_signals, "hands_free:")
    public = _has_signal(heuristic_signals, "publik:")
    private = _has_signal(heuristic_signals, "privat:")

    if hands_free:
        if situation != Situation.HANDS_FREE:
            signals.append("guardrail:situation=hands_free")
        situation = Situation.HANDS_FREE
    elif public:
        if situation != Situation.PUBLIC:
            signals.append("guardrail:situation=public")
        situation = Situation.PUBLIC
    elif private:
        if situation != Situation.PRIVATE:
            signals.append("guardrail:situation=private")
        situation = Situation.PRIVATE
    elif situation != Situation.UNKNOWN:
        # Tidak ada bukti tekstual untuk label situasi dari LLM. Jangan
        # menebak "private" (itu akan memberi bonus avatar tanpa dasar);
        # tandai unknown agar tetap bisa diaudit.
        signals.append("guardrail:situation=unknown(no-evidence)")
        situation = Situation.UNKNOWN

    interpersonal = _has_signal(heuristic_signals, "interpersonal:")
    technical = _has_signal(heuristic_signals, "teknis:")
    quick_question = "pertanyaan singkat" in heuristic_signals

    if interpersonal:
        if intent != Intent.INTERPERSONAL:
            signals.append("guardrail:intent=interpersonal")
        intent = Intent.INTERPERSONAL
    elif technical:
        if intent != Intent.TECHNICAL:
            signals.append("guardrail:intent=technical")
        intent = Intent.TECHNICAL
    elif quick_question:
        if intent != Intent.QUICK_QUESTION:
            signals.append("guardrail:intent=quick_question")
        intent = Intent.QUICK_QUESTION
    elif (
        heuristic["intent"] == Intent.QUICK_QUESTION
        and intent == Intent.TECHNICAL
    ):
        # Short message with no analytical keyword should not become "technical".
        signals.append("guardrail:intent=quick_question(default)")
        intent = Intent.QUICK_QUESTION

    if _has_signal(heuristic_signals, "urgent:") and urgency != Urgency.HIGH:
        signals.append("guardrail:urgency=high")
        urgency = Urgency.HIGH

    return {
        "intent": intent,
        "urgency": urgency,
        "situation": situation,
        "bandwidth": llm_result["bandwidth"],
        "signals": signals,
    }


def _llm_extract(
    text: str, *, use_llm: bool, bandwidth: Bandwidth
) -> dict[str, Any] | None:
    if not use_llm or not text_qwen.is_available(timeout=1.0):
        return None

    prompt = (
        "Ekstrak konteks dari pesan pengguna berikut.\n"
        "intent: technical | quick_question | interpersonal\n"
        "urgency: low | medium | high\n"
        "Gunakan urgency=low jika tidak ada sinyal mendesak atau penundaan.\n"
        "situation: private | public | hands_free | unknown\n"
        "Gunakan situation=unknown jika pesan tidak memberi bukti situasi apa pun.\n"
        f"Sinyal jaringan dari perangkat: {bandwidth.value}\n"
        "Balas JSON: {\"intent\": ..., \"urgency\": ..., \"situation\": ..., "
        "\"signals\": [alasan singkat]}\n\n"
        f"Pesan: {text}"
    )
    try:
        result = text_qwen.generate_json(prompt)
        intent = Intent(result["intent"])
        urgency = Urgency(result["urgency"])
        situation = Situation(result["situation"])
        signals = result.get("signals", [])
        if not isinstance(signals, list):
            signals = []
        detected = {
            "intent": intent,
            "urgency": urgency,
            "situation": situation,
            "bandwidth": bandwidth,
            "signals": [f"llm:{signal}" for signal in signals if isinstance(signal, str)]
            or ["llm"],
        }
        return _apply_guardrails(detected, _heuristic(text, bandwidth))
    except (KeyError, ValueError, RuntimeError, TypeError):
        return None


def extract_context(
    text: str,
    *,
    historical_preference: Modality | None = None,
    use_llm: bool | None = None,
    bandwidth: str | None = None,
) -> DetectedContext:
    """Extract SRS context parameters (termasuk sinyal bandwidth dari klien)."""
    enable_llm = settings.extractor_use_llm if use_llm is None else use_llm
    normalized_bandwidth = _normalize_bandwidth(bandwidth)
    detected = _llm_extract(
        text, use_llm=enable_llm, bandwidth=normalized_bandwidth
    ) or _heuristic(text, normalized_bandwidth)

    return DetectedContext(
        intent=detected["intent"],
        urgency=detected["urgency"],
        situation=detected["situation"],
        bandwidth=detected["bandwidth"],
        historical_preference=historical_preference,
        signals=detected["signals"],
    )
