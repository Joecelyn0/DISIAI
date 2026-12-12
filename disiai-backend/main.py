"""DISIAI FastAPI middleware: adaptive multimodal routing with human confirmation."""

import logging
import time
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import db
from config import settings
from engine import (
    DetectedContext,
    Intent,
    Modality,
    Recommendation,
    Situation,
    Urgency,
    detect_explicit_modality,
    recommend,
)
from extractor import extract_context
from handlers import avatar_sadtalker, text_qwen, voice_whisper
from interaction import evaluate_interaction
from logger import get_evaluation_logs, log_evaluation
from memory import (
    build_context_summary,
    get_interaction_state,
    get_message,
    get_messages,
    get_preference,
    init_db,
    list_conversations,
    record_preference,
    save_message,
    set_interaction_modality,
    update_message_metadata,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.static_dir.mkdir(parents=True, exist_ok=True)
    (settings.static_dir / "mock" / "out").mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/media", StaticFiles(directory=settings.static_dir), name="media")


@app.exception_handler(Exception)
async def internal_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Always return JSON so the test client never parses 'Internal Server Error'."""
    logging.getLogger("disiai").exception(
        "Gagal menangani %s %s", request.method, request.url.path, exc_info=exc
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": (
                "Backend sedang mengalami gangguan (misalnya koneksi database). "
                "Tunggu beberapa detik lalu coba lagi."
            )
        },
    )


class ExtractRequest(BaseModel):
    conversation_id: str
    text: str
    use_llm: bool | None = None
    bandwidth: str | None = None


class RecommendRequest(BaseModel):
    conversation_id: str
    text: str = Field(min_length=1)
    input_modality: Modality = Modality.TEXT
    use_llm: bool | None = None
    bandwidth: str | None = None
    # Structured answers from the "bantu pilih mode" wizard. They are explicit
    # user input, so they outrank keyword/LLM inference.
    intent: Intent | None = None
    urgency: Urgency | None = None
    situation: Situation | None = None
    typing_comfortable: bool | None = None


class ConfirmRequest(BaseModel):
    conversation_id: str
    message_id: int
    decision: Literal["accept", "reject"]
    target_modality: Modality | None = None


class SwitchRequest(BaseModel):
    conversation_id: str
    from_modality: Modality
    to_modality: Modality
    source: Literal["button", "prompt"] = "button"


class SwitchConfirmRequest(BaseModel):
    conversation_id: str
    switch_id: int
    decision: Literal["accept", "reject"]


class InteractionUndoRequest(BaseModel):
    conversation_id: str
    to_modality: Modality


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "env": settings.env,
        "ollama_reachable": text_qwen.is_available(),
        "ollama_model": settings.ollama_model,
        "llm_provider": text_qwen.provider(),
        "llm_model": text_qwen.active_model(),
        "database_backend": db.backend_name(),
        "database": db.display_name(),
        "database_ready": db.is_ready(),
        "mock_video_ready": settings.resolve_path(settings.mock_video_path).exists(),
        "interaction_auto_switch_enabled": bool(
            settings.interaction_auto_switch_enabled
        ),
        "interaction_dissatisfaction_threshold": int(
            settings.interaction_dissatisfaction_threshold
        ),
    }


@app.post("/context/extract")
def extract(request: ExtractRequest) -> dict[str, Any]:
    preference = get_preference(request.conversation_id)
    context = extract_context(
        request.text,
        historical_preference=preference,
        use_llm=request.use_llm,
        bandwidth=request.bandwidth,
    )
    return context.as_dict()


@app.post("/recommend")
def recommend_endpoint(request: RecommendRequest) -> dict[str, Any]:
    """Analyze a message and return recommendation metadata only (HITL gate)."""
    preference = get_preference(request.conversation_id)
    context = extract_context(
        request.text,
        historical_preference=preference,
        use_llm=request.use_llm,
        bandwidth=request.bandwidth,
    )
    explicit_signals: list[str] = []
    for field, value in (
        ("intent", request.intent),
        ("urgency", request.urgency),
        ("situation", request.situation),
    ):
        if value is not None and getattr(context, field) != value:
            setattr(context, field, value)
            explicit_signals.append(f"explicit:{field}={value.value}")
    if (
        request.typing_comfortable is not None
        and context.typing_comfortable != request.typing_comfortable
    ):
        context.typing_comfortable = request.typing_comfortable
        explicit_signals.append(
            f"explicit:typing_comfortable={str(request.typing_comfortable).lower()}"
        )
    if explicit_signals:
        context.signals = [*context.signals, *explicit_signals]

    suggestion = recommend(context, request.text)

    from_modality = request.input_modality.value
    to_modality = suggestion.recommended_modality.value
    switch_detected = to_modality != from_modality
    explicit_modality = detect_explicit_modality(request.text)

    # Revisi bimbingan 3: nilai reaksi pengguna terhadap jawaban sebelumnya.
    # Ini satu-satunya jalur yang boleh mengubah modalitas tanpa HITL, dan hanya
    # setelah ambang ketidakpuasan berulang tercapai.
    interaction = evaluate_interaction(
        request.conversation_id,
        user_text=request.text,
        current_modality=request.input_modality,
        use_llm=request.use_llm,
        bandwidth=context.bandwidth,
    )
    auto_switch = interaction.get("auto_switch")

    message_id = save_message(
        conversation_id=request.conversation_id,
        role="user",
        modality=from_modality,
        content=request.text,
        metadata={
            "detected_context": context.as_dict(),
            "recommendation": suggestion.model_dump(mode="json"),
            "scenario_scores": suggestion.scenario_scores,
            "active_scenarios": suggestion.active_scenarios,
            "recommended_at_ms": int(time.time() * 1000),
            "input_modality": from_modality,
            "modality_switch_detected": switch_detected,
            "from_modality": from_modality,
            "to_modality": to_modality,
            "explicit_modality": (
                explicit_modality.value if explicit_modality is not None else None
            ),
            "interaction": interaction,
            "auto_switch": auto_switch,
        },
    )
    return {
        "conversation_id": request.conversation_id,
        "message_id": message_id,
        "current_modality": from_modality,
        "active_modality": (
            auto_switch["to_modality"] if auto_switch else from_modality
        ),
        "detected_context": context.as_dict(),
        "recommended_modality": to_modality,
        "modality_switch_detected": switch_detected,
        "from_modality": from_modality,
        "to_modality": to_modality,
        "explicit_modality": (
            explicit_modality.value if explicit_modality is not None else None
        ),
        "reason": suggestion.reason,
        "confidence": suggestion.confidence,
        "scores": suggestion.scores,
        "scenario_scores": suggestion.scenario_scores,
        "active_scenarios": suggestion.active_scenarios,
        "escalation_level": suggestion.escalation_level,
        "interaction": interaction,
        "auto_switch": auto_switch,
        "requires_user_confirmation": auto_switch is None,
    }


def _answer_with_context(
    context_summary: str, user_text: str, *, modality: Modality
) -> tuple[str, bool]:
    modality_hint = {
        Modality.TEXT: "Jawab dengan teks yang jelas dan terstruktur.",
        Modality.VOICE: "Jawab singkat, natural, dan enak didengar saat diucapkan.",
        Modality.AVATAR: "Jawab ramah, ekspresif, dan natural seperti percakapan tatap muka.",
    }[modality]
    try:
        reply = text_qwen.chat_completion(
            [
                {
                    "role": "system",
                    "content": (
                        "Kamu adalah DISIAI, asisten adaptif multimodal. "
                        "Jawab pertanyaan pengguna secara langsung, membantu, dan relevan. "
                        "Dalam DISIAI, 'routing multimodal' atau 'modalitas' berarti memilih "
                        "cara interaksi text/voice/avatar, BUKAN sistem transportasi. "
                        "Gunakan ringkasan konteks hanya untuk kontinuitas percakapan; "
                        "jangan mengarang situasi pengguna (misalnya sedang menyetir, sakit, "
                        "atau di tempat tertentu) kecuali disebutkan jelas di pesan pengguna. "
                        f"Modalitas aktif saat ini: {modality.value}. {modality_hint}\n\n"
                        f"{context_summary}"
                    ),
                },
                {"role": "user", "content": user_text},
            ]
        )
        return reply, False
    except RuntimeError:
        return (
            "(Mode demo: Qwen belum tersedia) Konteks sebelumnya sudah diterima. "
            f"Pertanyaan Anda: {user_text}",
            True,
        )


def _dispatch(
    modality: Modality,
    *,
    context_summary: str,
    user_text: str,
) -> tuple[str, dict[str, Any]]:
    answer, fallback = _answer_with_context(
        context_summary, user_text, modality=modality
    )
    media: dict[str, Any] = {"fallback": fallback}

    if modality == Modality.VOICE:
        try:
            media.update(voice_whisper.synthesize_sync(answer))
        except RuntimeError as exc:
            media["voice_error"] = str(exc)
    elif modality == Modality.AVATAR:
        try:
            speech = voice_whisper.synthesize_sync(answer)
            media.update(speech)
        except RuntimeError as exc:
            media["voice_error"] = str(exc)
        media.update(avatar_sadtalker.generate(answer, audio_url=media.get("audio_url")))

    return answer, media


@app.post("/confirm")
def confirm(request: ConfirmRequest) -> dict[str, Any]:
    """Apply the user's accept/reject decision, keep context, and log evaluation."""
    message = get_message(request.message_id)
    if not message or message["conversation_id"] != request.conversation_id:
        raise HTTPException(status_code=404, detail="Pesan tidak ditemukan")

    metadata = message["metadata"]
    context = DetectedContext.model_validate(metadata["detected_context"])
    suggestion = Recommendation.model_validate(metadata["recommendation"])
    recommended_at = int(metadata.get("recommended_at_ms", time.time() * 1000))

    accepted = request.decision == "accept"
    target = (
        request.target_modality or suggestion.recommended_modality
        if accepted
        else Modality(message["metadata"].get("input_modality", "text"))
    )

    context_summary = build_context_summary(
        request.conversation_id, exclude_message_id=request.message_id
    )
    answer, media = _dispatch(target, context_summary=context_summary, user_text=message["content"])

    if accepted:
        record_preference(request.conversation_id, target.value)
        previous_active = str(metadata.get("input_modality", "text"))
        auto_switch_meta = metadata.get("auto_switch") or {}
        set_interaction_modality(
            request.conversation_id,
            target.value,
            reset_streak=(
                target.value != previous_active
                or bool(auto_switch_meta.get("applied"))
            ),
        )

    interaction = metadata.get("interaction") or {}
    auto_switch = metadata.get("auto_switch") or {}
    if interaction.get("satisfaction"):
        satisfaction = interaction["satisfaction"]
        context.signals = [
            *context.signals,
            f"interaction:satisfaction={satisfaction.get('label')}",
            f"interaction:streak={interaction.get('dissatisfaction_streak')}",
        ]
    if auto_switch.get("applied"):
        context.signals = [
            *context.signals,
            (
                "interaction:auto_switch="
                f"{auto_switch.get('from_modality')}->{auto_switch.get('to_modality')}"
            ),
        ]

    save_message(
        conversation_id=request.conversation_id,
        role="assistant",
        modality=target.value,
        content=answer,
        metadata={
            "media": media,
            "context_summary": context_summary,
            "interaction": interaction,
            "auto_switch": auto_switch,
        },
    )

    latency_ms = int(max(0, time.time() * 1000 - recommended_at))
    reason = suggestion.reason
    if auto_switch.get("applied"):
        reason += (
            " Auto-switch eskalasi: "
            f"{auto_switch.get('from_modality')} -> {auto_switch.get('to_modality')} "
            f"setelah {auto_switch.get('trigger_streak')} respons tidak memuaskan."
        )

    evaluation_id = _log_with_connection(
        conversation_id=request.conversation_id,
        detected_context=context.as_dict(),
        recommended_modality=suggestion.recommended_modality.value,
        user_decision=request.decision,
        switching_latency_ms=latency_ms,
        target_modality=target.value,
        reason=reason,
        confidence=suggestion.confidence,
        modality_switch_detected=(
            bool(metadata.get("modality_switch_detected", False))
            or bool(auto_switch.get("applied"))
        ),
        from_modality=(
            auto_switch.get("from_modality") or metadata.get("from_modality")
        ),
        to_modality=(auto_switch.get("to_modality") or metadata.get("to_modality")),
    )

    return {
        "conversation_id": request.conversation_id,
        "decision": request.decision,
        "active_modality": target.value,
        "answer": answer,
        "media": media,
        "context_summary": context_summary,
        "evaluation_id": evaluation_id,
        "switching_latency_ms": latency_ms,
        "auto_switch": auto_switch,
    }


def _latest_detected_context(
    conversation_id: str, *, exclude_message_id: int | None = None
) -> dict[str, Any]:
    """Reuse the most recent detected context when a switch is user-initiated."""
    for message in reversed(get_messages(conversation_id, limit=30)):
        if message["id"] == exclude_message_id:
            continue
        context = message["metadata"].get("detected_context")
        if context:
            return dict(context)
    return {
        "intent": Intent.QUICK_QUESTION.value,
        "urgency": Urgency.LOW.value,
        "situation": Situation.UNKNOWN.value,
        "bandwidth": "unknown",
        "historical_preference": None,
        "typing_comfortable": None,
        "signals": [],
    }


@app.post("/switch/request")
def switch_request(request: SwitchRequest) -> dict[str, Any]:
    """Create a pending modality switch. Nothing changes until /switch/confirm."""
    if request.from_modality == request.to_modality:
        return {
            "conversation_id": request.conversation_id,
            "switch_id": None,
            "from_modality": request.from_modality.value,
            "to_modality": request.to_modality.value,
            "active_modality": request.from_modality.value,
            "requires_user_confirmation": False,
            "reason": "Modalitas tujuan sama dengan modalitas aktif.",
        }

    requested_at_ms = int(time.time() * 1000)
    switch_id = save_message(
        conversation_id=request.conversation_id,
        role="switch_request",
        modality=request.from_modality.value,
        content=(
            f"Permintaan pindah modalitas "
            f"{request.from_modality.value} -> {request.to_modality.value}"
        ),
        metadata={
            "kind": "switch_request",
            "from_modality": request.from_modality.value,
            "to_modality": request.to_modality.value,
            "source": request.source,
            "requested_at_ms": requested_at_ms,
        },
    )
    return {
        "conversation_id": request.conversation_id,
        "switch_id": switch_id,
        "from_modality": request.from_modality.value,
        "to_modality": request.to_modality.value,
        "recommended_modality": request.to_modality.value,
        "active_modality": request.from_modality.value,
        "reason": (
            "Kamu meminta pindah dari "
            f"{request.from_modality.value.capitalize()} ke "
            f"{request.to_modality.value.capitalize()}. "
            "Perpindahan baru aktif setelah kamu menyetujui."
        ),
        "confidence": 1.0,
        "requires_user_confirmation": True,
        "source": request.source,
    }


@app.post("/switch/confirm")
def switch_confirm(request: SwitchConfirmRequest) -> dict[str, Any]:
    """Apply or reject a pending modality switch and log the HITL decision."""
    record = get_message(request.switch_id)
    if (
        not record
        or record["conversation_id"] != request.conversation_id
        or record["role"] != "switch_request"
    ):
        raise HTTPException(status_code=404, detail="Permintaan switch tidak ditemukan")

    metadata = record["metadata"]
    if metadata.get("kind") != "switch_request":
        raise HTTPException(status_code=400, detail="Pesan bukan permintaan switch")
    if metadata.get("decision"):
        raise HTTPException(status_code=409, detail="Switch ini sudah diputuskan")

    from_modality = Modality(metadata["from_modality"])
    to_modality = Modality(metadata["to_modality"])
    accepted = request.decision == "accept"
    target = to_modality if accepted else from_modality

    context = _latest_detected_context(
        request.conversation_id, exclude_message_id=request.switch_id
    )
    context["signals"] = [
        *context.get("signals", []),
        f"switch_source={metadata.get('source', 'button')}",
        f"explicit:switch_to={to_modality.value}",
    ]

    if accepted:
        record_preference(request.conversation_id, target.value)
        set_interaction_modality(request.conversation_id, target.value)

    requested_at_ms = int(metadata.get("requested_at_ms", time.time() * 1000))
    latency_ms = int(max(0, time.time() * 1000 - requested_at_ms))
    evaluation_id = _log_with_connection(
        conversation_id=request.conversation_id,
        detected_context=context,
        recommended_modality=to_modality.value,
        user_decision=request.decision,
        switching_latency_ms=latency_ms,
        target_modality=target.value,
        reason=(
            "Permintaan perpindahan modalitas dari pengguna: "
            f"{from_modality.value} -> {to_modality.value}."
        ),
        confidence=1.0,
        modality_switch_detected=from_modality != to_modality,
        from_modality=from_modality.value,
        to_modality=to_modality.value,
    )

    update_message_metadata(
        request.switch_id,
        {
            **metadata,
            "decision": request.decision,
            "decided_at_ms": int(time.time() * 1000),
        },
    )

    return {
        "conversation_id": request.conversation_id,
        "decision": request.decision,
        "active_modality": target.value,
        "from_modality": from_modality.value,
        "to_modality": to_modality.value,
        "evaluation_id": evaluation_id,
        "switching_latency_ms": latency_ms,
    }


@app.get("/interaction/state")
def interaction_state(conversation_id: str) -> dict[str, Any]:
    """Expose the current satisfaction streak for debugging and the demo UI."""
    state = get_interaction_state(conversation_id)
    return {
        "conversation_id": conversation_id,
        "state": state,
        "threshold": int(settings.interaction_dissatisfaction_threshold),
        "auto_switch_enabled": bool(settings.interaction_auto_switch_enabled),
    }


@app.post("/interaction/undo")
def interaction_undo(request: InteractionUndoRequest) -> dict[str, Any]:
    """Undo an automatic escalation by restoring the previous modality."""
    state = get_interaction_state(request.conversation_id) or {}
    from_modality = str(state.get("modality", "text"))
    target = request.to_modality.value
    if from_modality != target:
        latest = get_messages(request.conversation_id, limit=1)
        detected_context: dict[str, Any] = {}
        if latest:
            detected_context = latest[-1].get("metadata", {}).get(
                "detected_context", {}
            )
        _log_with_connection(
            conversation_id=request.conversation_id,
            detected_context=detected_context,
            recommended_modality=from_modality,
            user_decision="undo",
            switching_latency_ms=0,
            target_modality=target,
            reason=(
                "Pengguna membatalkan auto-switch eskalasi: "
                f"{from_modality} -> {target}."
            ),
            confidence=1.0,
            modality_switch_detected=True,
            from_modality=from_modality,
            to_modality=target,
        )
    set_interaction_modality(request.conversation_id, target)
    return {
        "conversation_id": request.conversation_id,
        "active_modality": target,
        "message": (
            "Eskalasi otomatis dibatalkan. Mode kembali ke "
            f"{target}."
        ),
    }


def _log_with_connection(**kwargs: Any) -> int:
    with db.get_connection() as connection:
        return log_evaluation(connection, **kwargs)


@app.post("/voice/transcribe")
async def transcribe_audio(file: UploadFile = File(...)) -> dict[str, Any]:
    audio_bytes = await file.read()
    try:
        return voice_whisper.transcribe(audio_bytes, filename=file.filename or "audio.wav")
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/conversations")
def conversations(limit: int = 50) -> dict[str, Any]:
    return {"conversations": list_conversations(limit=limit)}


@app.get("/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: str) -> dict[str, Any]:
    return {"messages": get_messages(conversation_id)}


@app.get("/evaluations")
def evaluations(conversation_id: str | None = None, limit: int = 100) -> dict[str, Any]:
    return {"logs": _logs_with_connection(conversation_id=conversation_id, limit=limit)}


def _logs_with_connection(**kwargs: Any) -> list[dict[str, Any]]:
    with db.get_connection() as connection:
        return get_evaluation_logs(connection, **kwargs)
