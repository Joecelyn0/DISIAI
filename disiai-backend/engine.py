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
    # Rincian skor per skenario/tugas. Jumlah kolom modalitas pada
    # `scenario_scores` selalu sama dengan `scores`; field ini dipakai untuk
    # audit dan penjelasan, bukan untuk mengubah pemenang.
    scenario_scores: dict[str, dict[str, float]] = Field(default_factory=dict)
    active_scenarios: list[str] = Field(default_factory=list)
    escalation_level: int = 1


# Tangga kekayaan komunikasi. Level 1 paling ringan (teks), level 3 paling
# kaya (avatar). Eskalasi otomatis naik satu tingkat setelah pola respons
# pengguna dinilai tidak memuaskan secara berulang.
ESCALATION_LADDER: tuple[Modality, ...] = (
    Modality.TEXT,
    Modality.VOICE,
    Modality.AVATAR,
)

SCENARIO_LABELS: dict[str, str] = {
    "teknis_analitis": "Tugas teknis/analitis dan dokumen panjang",
    "privasi_publik": "Ruang publik membutuhkan privasi",
    "bandwidth_rendah": "Koneksi rendah: teks paling ringan",
    "preferensi_mengetik": "Preferensi mengetik dari wizard",
    "hands_free": "Tangan tidak bebas (hands-free)",
    "mendesak_singkat": "Kebutuhan cepat/pertanyaan singkat",
    "interpersonal": "Simulasi interpersonal/konsultasi",
    "bandwidth_tinggi": "Koneksi tinggi mendukung avatar",
    "permintaan_eksplisit": "Permintaan modalitas eksplisit",
    "preferensi_historis": "Preferensi historis percakapan",
}


def escalation_level(modality: Modality) -> int:
    """Return 1 (text), 2 (voice), or 3 (avatar)."""
    return ESCALATION_LADDER.index(modality) + 1


def _initial_scores() -> dict[Modality, float]:
    return {modality: 0.0 for modality in Modality}


# Permintaan modalitas yang diucapkan langsung oleh pengguna, misalnya
# "bisa pindah modalitas ke voice?" atau "kasih jawaban pakai suara".
_MODALITY_REQUEST_PATTERNS: dict[Modality, tuple[str, ...]] = {
    Modality.VOICE: (
        # "suara" adalah kata yang paling sering dipakai, bukan hanya "voice".
        r"\b(?:pindah(?:kan)?|ganti|ubah|pakai|gunakan|pilih|mode|modalitas|via)\b.{0,30}\b(?:voice|suara|audio)\b",
        r"\b(?:voice|suara|audio)\s*(?:saja|aja|ya|dong|nih)\b",
        r"\b(?:jawab(?:an)?|kirim|sampaikan|beri|kasih|balas)\b.{0,30}\b(?:suara|voice|audio)\b",
        r"\b(?:dengar|denger|mendengar)\b.{0,20}\b(?:jawaban|suara|voice)\b",
    ),
    Modality.TEXT: (
        r"\b(?:pindah(?:kan)?|ganti|ubah|pakai|gunakan|pilih|mode|modalitas|via)\b.{0,30}\b(?:text|teks|tulisan)\b",
        r"\b(?:teks|text|tulisan)\s*(?:saja|aja|ya|dong|nih)\b",
        r"\b(?:tulis|ketik)\s+(?:jawaban|responsnya|saja)\b",
        r"\b(?:kirim|balas|jawab(?:lah)?)\b.{0,30}\b(?:teks|text|tulisan)\b",
    ),
    Modality.AVATAR: (
        r"\b(?:pindah(?:kan)?|ganti|ubah|pakai|gunakan|pilih|mode|modalitas|via)\b.{0,30}\b(?:avatar|video)\b",
        r"\b(?:avatar|video)\s*(?:saja|aja|ya|dong|nih)\b",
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


def next_escalation_modality(
    current: Modality,
    *,
    text: str = "",
    bandwidth: Bandwidth = Bandwidth.UNKNOWN,
) -> Modality:
    """Pick the next modality one level up the richness ladder.

    Negative requests are hard constraints here too: a modality that the user
    explicitly rejects is skipped. Avatar is skipped on low bandwidth because
    video is the heaviest payload. If every higher level is blocked, the ladder
    wraps around to the lightest eligible modality (text).
    """
    negated = _negated_modalities(text)
    start = ESCALATION_LADDER.index(current)
    for step in range(1, len(ESCALATION_LADDER) + 1):
        candidate = ESCALATION_LADDER[(start + step) % len(ESCALATION_LADDER)]
        if candidate in negated:
            continue
        if candidate == Modality.AVATAR and bandwidth == Bandwidth.LOW:
            continue
        return candidate
    return current


def _has_any_signal(signals: list[str], prefixes: tuple[str, ...]) -> bool:
    return any(str(signal).startswith(prefixes) for signal in signals)


def _scenario_items(
    context: DetectedContext, text: str
) -> list[tuple[str, Modality, float, str]]:
    """Return every active rule as (scenario, modality, weight, reason).

    The weights are identical to the original flat rule table. Grouping them by
    task scenario makes the calculation auditable: `scenario_scores` is just the
    sum of these items, so the winner never changes.
    """
    items: list[tuple[str, Modality, float, str]] = []

    def add(scenario: str, modality: Modality, weight: float, label: str) -> None:
        items.append((scenario, modality, weight, label))

    # Text: analytical/technical/long tasks, or public space (privacy).
    if context.intent == Intent.TECHNICAL:
        add("teknis_analitis", Modality.TEXT, 0.65, "tugas bersifat teknis/analitis")
    if len(text) > 400:
        add(
            "teknis_analitis",
            Modality.TEXT,
            0.15,
            "pesan panjang cocok dibaca sebagai teks",
        )
    if any(
        marker in text.lower()
        for marker in ("```", "def ", "function ", "debug", "kode")
    ):
        add("teknis_analitis", Modality.TEXT, 0.20, "pesan mengandung kode/teknis")
    if context.situation == Situation.PUBLIC:
        add(
            "privasi_publik",
            Modality.TEXT,
            0.55,
            "ruang publik membutuhkan privasi teks",
        )
    if context.bandwidth == Bandwidth.LOW:
        add(
            "bandwidth_rendah",
            Modality.TEXT,
            0.45,
            "bandwidth rendah: teks paling ringan",
        )
    elif context.bandwidth == Bandwidth.HIGH:
        add(
            "bandwidth_tinggi",
            Modality.AVATAR,
            0.10,
            "bandwidth tinggi mendukung video/avatar",
        )
    if context.typing_comfortable:
        add(
            "preferensi_mengetik",
            Modality.TEXT,
            1.00,
            "pengguna menyatakan nyaman mengetik",
        )

    # Voice: hands-free or urgent/quick answers.
    if context.situation == Situation.HANDS_FREE:
        add(
            "hands_free",
            Modality.VOICE,
            0.75,
            "kondisi hands-free lebih aman dengan suara",
        )
    if context.urgency == Urgency.HIGH:
        add(
            "mendesak_singkat",
            Modality.VOICE,
            0.65,
            "urgensi tinggi membutuhkan jawaban cepat",
        )
    if context.intent == Intent.QUICK_QUESTION:
        add("mendesak_singkat", Modality.VOICE, 0.15, "pertanyaan singkat")
    if context.typing_comfortable is False:
        add(
            "preferensi_mengetik",
            Modality.VOICE,
            0.20,
            "pengguna menyatakan tidak nyaman mengetik, suara lebih ringan",
        )
    if 0 < len(text) <= 80:
        add("mendesak_singkat", Modality.VOICE, 0.10, "pesan singkat")

    # Avatar: interview / reflective consultation / virtual face-to-face.
    if context.intent == Intent.INTERPERSONAL:
        add(
            "interpersonal",
            Modality.AVATAR,
            0.75,
            "interaksi interpersonal/simulasi terdeteksi",
        )
    if any(
        keyword in text.lower()
        for keyword in (
            "wawancara",
            "interview",
            "konsultasi",
            "refleksi",
            "curhat",
            "tatap muka",
        )
    ):
        add(
            "interpersonal",
            Modality.AVATAR,
            0.90,
            "kebutuhan simulasi wawancara/konsultasi/refleksi",
        )
    # Bonus privat hanya diberikan jika ada bukti eksplisit (kata kunci di teks
    # atau jawaban wizard), bukan karena default/tebakan LLM.
    private_evidence = _has_any_signal(
        context.signals,
        ("privat:", "guardrail:situation=private", "explicit:situation=private"),
    )
    if context.situation == Situation.PRIVATE and private_evidence:
        add(
            "interpersonal",
            Modality.AVATAR,
            0.20,
            "konteks privat mendukung tatap muka virtual",
        )

    # Direct user request wins over inferred context, but still goes through HITL.
    explicit_modality = _explicit_modality_request(text)
    if explicit_modality is not None:
        add(
            "permintaan_eksplisit",
            explicit_modality,
            1.00,
            f"pengguna secara eksplisit meminta modalitas {explicit_modality.value}",
        )

    # Historical preference is only a small tie-breaker, never an override.
    if context.historical_preference:
        add(
            "preferensi_historis",
            context.historical_preference,
            0.12,
            f"preferensi historis pengguna: {context.historical_preference.value}",
        )

    return items


def recommend(context: DetectedContext, text: str = "") -> Recommendation:
    """Apply the SRS rules and return a recommendation.

    The engine itself does not execute a switch. The only exception is the
    escalation path in `interaction.py`, which may auto-switch after a repeated
    dissatisfaction pattern; that path is logged and can be undone.
    """
    scores = _initial_scores()
    reasons: dict[Modality, list[str]] = {modality: [] for modality in Modality}
    scenario_scores: dict[str, dict[str, float]] = {}
    negated_modalities = _negated_modalities(text)

    for scenario, modality, weight, label in _scenario_items(context, text):
        scores[modality] += weight
        reasons[modality].append(label)
        bucket = scenario_scores.setdefault(
            scenario, {m.value: 0.0 for m in Modality}
        )
        bucket[modality.value] += weight

    explicit_modality = _explicit_modality_request(text)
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
            delta = strongest_other + 0.50 - scores[explicit_modality]
            scores[explicit_modality] = strongest_other + 0.50
            reasons[explicit_modality].append(
                "permintaan eksplisit mengalahkan konteks lain (hard override)"
            )
            bucket = scenario_scores.setdefault(
                "permintaan_eksplisit", {m.value: 0.0 for m in Modality}
            )
            bucket[explicit_modality.value] += delta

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

    active_scenarios = [
        scenario
        for scenario in SCENARIO_LABELS
        if any(value > 0 for value in scenario_scores.get(scenario, {}).values())
    ]

    return Recommendation(
        recommended_modality=winner,
        reason=reason,
        confidence=confidence,
        scores={m.value: round(scores[m], 2) for m in order},
        scenario_scores={
            scenario: {
                modality.value: round(values.get(modality.value, 0.0), 2)
                for modality in order
            }
            for scenario, values in scenario_scores.items()
        },
        active_scenarios=active_scenarios,
        escalation_level=escalation_level(winner),
    )
