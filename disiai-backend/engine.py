"""Deterministic rule-based modality recommendation engine."""

import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Intent(str, Enum):
    TECHNICAL = "technical"
    QUICK_QUESTION = "quick_question"
    INTERPERSONAL = "interpersonal"


class Urgency(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Situation(str, Enum):
    PRIVATE = "private"
    PUBLIC = "public"
    HANDS_FREE = "hands_free"
    # Tidak ada bukti tekstual yang cukup. Sengaja dibedakan dari PRIVATE agar
    # engine tidak memberi bonus privat tanpa dasar yang bisa diaudit.
    UNKNOWN = "unknown"


class Modality(str, Enum):
    TEXT = "text"
    VOICE = "voice"
    AVATAR = "avatar"


class Bandwidth(str, Enum):
    """Network signal from the client (Tahap 2: bandwidth variable)."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    UNKNOWN = "unknown"


class DetectedContext(BaseModel):
    intent: Intent
    urgency: Urgency
    situation: Situation
    bandwidth: Bandwidth = Bandwidth.UNKNOWN
    historical_preference: Modality | None = None
    # Explicit answer from the "bantu pilih mode" wizard. It is direct user
    # input, not an inference, so it carries a strong but auditable weight.
    typing_comfortable: bool | None = None
    signals: list[str] = Field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent.value,
            "urgency": self.urgency.value,
            "situation": self.situation.value,
            "bandwidth": self.bandwidth.value,
            "historical_preference": (
                self.historical_preference.value if self.historical_preference else None
            ),
            "typing_comfortable": self.typing_comfortable,
            "signals": self.signals,
        }


class Recommendation(BaseModel):
    recommended_modality: Modality
    reason: str
    confidence: float
    scores: dict[str, float]


def _initial_scores() -> dict[Modality, float]:
    return {modality: 0.0 for modality in Modality}


# Permintaan modalitas yang diucapkan langsung oleh pengguna, misalnya
# "bisa pindah modalitas ke voice?" atau "kasih jawaban pakai suara".
_MODALITY_REQUEST_PATTERNS: dict[Modality, tuple[str, ...]] = {
    Modality.VOICE: (
        r"\b(?:pindah(?:kan)?|ganti|ubah|pakai|gunakan|pilih|mode|modalitas|via)\b.{0,30}\bvoice\b",
        r"\bvoice\s*(?:saja|aja|ya|dong|nih)\b",
        r"\b(?:jawab|kirim|sampaikan|beri|kasih|balas)\b.{0,30}\b(?:suara|voice)\b",
        r"\b(?:dengar|denger|mendengar)\b.{0,20}\b(?:jawaban|suara)\b",
    ),
    Modality.TEXT: (
        r"\b(?:pindah(?:kan)?|ganti|pakai|gunakan|pilih|mode|modalitas|via)\b.{0,30}\btext\b",
        r"\b(?:teks|text)\s*(?:saja|aja|ya|dong|nih)\b",
        r"\b(?:tulis|ketik)\s+(?:jawaban|responsnya|saja)\b",
        r"\b(?:kirim|balas|jawab|jawablah)\b.{0,30}\b(?:teks|text)\b",
    ),
    Modality.AVATAR: (
        r"\b(?:pindah(?:kan)?|ganti|pakai|gunakan|pilih|mode|modalitas|via)\b.{0,30}\bavatar\b",
        r"\bavatar\s*(?:saja|aja|ya|dong|nih)\b",
    ),
}

# Negasi dihitung per modalitas dan dibatasi satu klausa. Tanpa batas klausa,
# "jangan pakai suara, tapi pakai avatar" akan salah menandai avatar ikut
# dinegasikan karena pola greedy menyeberangi koma.
_NEGATED_MODALITY_PATTERNS: dict[Modality, str] = {
    Modality.VOICE: (
        r"\b(?:jangan|tidak|tanpa|matikan|nonaktifkan)\b[^,.;!?]{0,30}?"
        r"\b(?:suara|voice)\b"
    ),
    Modality.TEXT: (
        r"\b(?:jangan|tidak|tanpa|matikan|nonaktifkan)\b[^,.;!?]{0,30}?"
        r"\b(?:teks|text)\b"
    ),
    Modality.AVATAR: (
        r"\b(?:jangan|tidak|tanpa|matikan|nonaktifkan)\b[^,.;!?]{0,30}?"
        r"\b(?:avatar|video)\b"
    ),
}


def _negated_modalities(text: str) -> set[Modality]:
    """Return modalities negated in the same clause as the negation word."""
    lowered = text.lower()
    return {
        modality
        for modality, pattern in _NEGATED_MODALITY_PATTERNS.items()
        if re.search(pattern, lowered)
    }


def _explicit_modality_request(text: str) -> Modality | None:
    """Detect a direct user request, ignoring negations such as 'jangan pakai suara'."""
    lowered = text.lower()
    candidates: list[tuple[int, Modality]] = []
    for modality, patterns in _MODALITY_REQUEST_PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, lowered)
            if match:
                candidates.append((match.end(), modality))
    if not candidates:
        return None

    negated = _negated_modalities(lowered)
    valid = [(position, modality) for position, modality in candidates if modality not in negated]
    if not valid:
        return None
    # Kalau beberapa modalitas disebut, yang terakhir dimaksudkan (mis. "dari X ke Y").
    return max(valid)[1]


def detect_explicit_modality(text: str) -> Modality | None:
    """Public wrapper for the explicit modality request detector."""
    return _explicit_modality_request(text)


def _has_any_signal(signals: list[str], prefixes: tuple[str, ...]) -> bool:
    return any(str(signal).startswith(prefixes) for signal in signals)


def recommend(context: DetectedContext, text: str = "") -> Recommendation:
    """Apply the SRS rules and return a recommendation (never auto-switch)."""
    scores = _initial_scores()
    reasons: dict[Modality, list[str]] = {modality: [] for modality in Modality}
    negated_modalities = _negated_modalities(text)

    def add(modality: Modality, weight: float, label: str) -> None:
        scores[modality] += weight
        reasons[modality].append(label)

    # Text: analytical/technical/long tasks, or public space (privacy).
    if context.intent == Intent.TECHNICAL:
        add(Modality.TEXT, 0.65, "tugas bersifat teknis/analitis")
    if len(text) > 400:
        add(Modality.TEXT, 0.15, "pesan panjang cocok dibaca sebagai teks")
    if any(marker in text.lower() for marker in ("```", "def ", "function ", "debug", "kode")):
        add(Modality.TEXT, 0.20, "pesan mengandung kode/teknis")
    if context.situation == Situation.PUBLIC:
        add(Modality.TEXT, 0.55, "ruang publik membutuhkan privasi teks")
    if context.bandwidth == Bandwidth.LOW:
        add(Modality.TEXT, 0.45, "bandwidth rendah: teks paling ringan")
    elif context.bandwidth == Bandwidth.HIGH:
        add(Modality.AVATAR, 0.10, "bandwidth tinggi mendukung video/avatar")
    if context.typing_comfortable:
        add(Modality.TEXT, 1.00, "pengguna menyatakan nyaman mengetik")

    # Voice: hands-free or urgent/quick answers.
    if context.situation == Situation.HANDS_FREE:
        add(Modality.VOICE, 0.75, "kondisi hands-free lebih aman dengan suara")
    if context.urgency == Urgency.HIGH:
        add(Modality.VOICE, 0.65, "urgensi tinggi membutuhkan jawaban cepat")
    if context.intent == Intent.QUICK_QUESTION:
        add(Modality.VOICE, 0.15, "pertanyaan singkat")
    if context.typing_comfortable is False:
        add(
            Modality.VOICE,
            0.20,
            "pengguna menyatakan tidak nyaman mengetik, suara lebih ringan",
        )
    if 0 < len(text) <= 80:
        add(Modality.VOICE, 0.10, "pesan singkat")

    # Avatar: interview / reflective consultation / virtual face-to-face.
    if context.intent == Intent.INTERPERSONAL:
        add(Modality.AVATAR, 0.75, "interaksi interpersonal/simulasi terdeteksi")
    if any(
        keyword in text.lower()
        for keyword in ("wawancara", "interview", "konsultasi", "refleksi", "curhat", "tatap muka")
    ):
        add(Modality.AVATAR, 0.90, "kebutuhan simulasi wawancara/konsultasi/refleksi")
    # Bonus privat hanya diberikan jika ada bukti eksplisit (kata kunci di teks
    # atau jawaban wizard), bukan karena default/tebakan LLM.
    private_evidence = _has_any_signal(
        context.signals,
        ("privat:", "guardrail:situation=private", "explicit:situation=private"),
    )
    if context.situation == Situation.PRIVATE and private_evidence:
        add(Modality.AVATAR, 0.20, "konteks privat mendukung tatap muka virtual")

    # Direct user request wins over inferred context, but still goes through HITL.
    explicit_modality = _explicit_modality_request(text)
    if explicit_modality is not None:
        add(
            explicit_modality,
            1.00,
            f"pengguna secara eksplisit meminta modalitas {explicit_modality.value}",
        )

    # Historical preference is only a small tie-breaker, never an override.
    if context.historical_preference:
        add(
            context.historical_preference,
            0.12,
            f"preferensi historis pengguna: {context.historical_preference.value}",
        )

    order = [Modality.TEXT, Modality.VOICE, Modality.AVATAR]
    # Modalitas yang dinegasikan dikeluarkan dari kandidat pemenang sebagai
    # batasan keras, bukan hanya diberi penalti skor.
    eligible = [modality for modality in order if modality not in negated_modalities]
    if not eligible:
        # Semua dinegasikan: tidak ada batasan yang bisa dipenuhi, kembali ke order normal.
        eligible = order

    if explicit_modality is not None:
        # Hard override: permintaan eksplisit tidak boleh kalah oleh akumulasi
        # konteks lain. Eksekusinya tetap menunggu persetujuan pengguna (HITL).
        strongest_other = max(
            (
                scores[modality]
                for modality in eligible
                if modality != explicit_modality
            ),
            default=0.0,
        )
        if scores[explicit_modality] <= strongest_other:
            scores[explicit_modality] = strongest_other + 0.50
            reasons[explicit_modality].append(
                "permintaan eksplisit mengalahkan konteks lain (hard override)"
            )

    winner = max(
        eligible, key=lambda modality: (scores[modality], -order.index(modality))
    )
    total = sum(scores.values())
    confidence = round(scores[winner] / total, 2) if total > 0 else 0.5
    confidence = min(0.95, max(0.55, confidence)) if scores[winner] > 0 else 0.5
    if explicit_modality is not None:
        # Permintaan langsung adalah sinyal paling pasti, bukan hasil inferensi.
        confidence = 0.95

    detail = "; ".join(reasons[winner]) if reasons[winner] else "tidak ada sinyal kuat; default Text"
    if negated_modalities:
        detail += (
            "; batasan keras: "
            + ", ".join(sorted(m.value for m in negated_modalities))
            + " dinegasikan pengguna"
        )
    reason = (
        f"Rekomendasi {winner.value.capitalize()}: {detail}. "
        + "Skor: "
        + ", ".join(f"{m.value}={scores[m]:.2f}" for m in order)
        + "."
    )

    return Recommendation(
        recommended_modality=winner,
        reason=reason,
        confidence=confidence,
        scores={m.value: round(scores[m], 2) for m in order},
    )
