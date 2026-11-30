"""Evaluation logging: every recommendation and the user's decision."""

import json
from datetime import datetime, timezone
from typing import Any

import db


_NEW_COLUMNS = (
    ("modality_switch_detected", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("from_modality", "TEXT"),
    ("to_modality", "TEXT"),
)


def init_evaluation_table(connection: db.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS evaluation_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            conversation_id TEXT NOT NULL,
            detected_context TEXT NOT NULL,
            recommended_modality TEXT NOT NULL,
            user_decision TEXT NOT NULL,
            switching_latency_ms INTEGER NOT NULL DEFAULT 0,
            target_modality TEXT,
            reason TEXT,
            confidence REAL
        )
        """
    )

    # Migration ringan untuk database yang sudah dibuat sebelum field switch ada.
    for column, definition in _NEW_COLUMNS:
        if not db.has_column(connection, "evaluation_log", column):
            connection.execute(
                f"ALTER TABLE evaluation_log ADD COLUMN {column} {definition}"
            )

    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_eval_conversation ON evaluation_log(conversation_id)"
    )
    connection.commit()


def log_evaluation(
    connection: db.Connection,
    *,
    conversation_id: str,
    detected_context: dict[str, Any],
    recommended_modality: str,
    user_decision: str,
    switching_latency_ms: int,
    target_modality: str | None = None,
    reason: str = "",
    confidence: float = 0.0,
    modality_switch_detected: bool = False,
    from_modality: str | None = None,
    to_modality: str | None = None,
) -> int:
    """Insert one transaction into the evaluation log and return its id."""
    return db.insert_and_get_id(
        connection,
        """
        INSERT INTO evaluation_log (
            timestamp, conversation_id, detected_context, recommended_modality,
            user_decision, switching_latency_ms, target_modality, reason, confidence,
            modality_switch_detected, from_modality, to_modality
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            conversation_id,
            json.dumps(detected_context, ensure_ascii=False),
            recommended_modality,
            user_decision,
            int(max(0, switching_latency_ms)),
            target_modality,
            reason,
            float(confidence),
            bool(modality_switch_detected),
            from_modality,
            to_modality,
        ),
    )


def get_evaluation_logs(
    connection: db.Connection,
    *,
    conversation_id: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    query = "SELECT * FROM evaluation_log"
    params: list[Any] = []
    if conversation_id:
        query += " WHERE conversation_id = ?"
        params.append(conversation_id)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)

    rows = connection.execute(query, params).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        item["detected_context"] = json.loads(item["detected_context"])
        results.append(item)
    return results
