"""Conversation memory, preferences and context handoff.

State is stored in SQLite by default, or in the ``disiai`` schema of Neon/Postgres
when DATABASE_URL is configured. See db.py for the adapter.
"""

import json
from datetime import datetime, timezone
from typing import Any

import db
from logger import init_evaluation_table


get_connection = db.get_connection


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def init_db() -> None:
    with db.get_connection() as connection:
        if db.DIALECT == "postgres":
            connection.execute(f"CREATE SCHEMA IF NOT EXISTS {db.SCHEMA}")
            connection.commit()

        statements = [
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                modality TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_messages_conversation
                ON messages(conversation_id, id)
            """,
            """
            CREATE TABLE IF NOT EXISTS preferences (
                conversation_id TEXT NOT NULL,
                modality TEXT NOT NULL,
                count INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (conversation_id, modality)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS interaction_state (
                conversation_id TEXT PRIMARY KEY,
                modality TEXT NOT NULL,
                dissatisfaction_streak INTEGER NOT NULL DEFAULT 0,
                last_label TEXT,
                last_score REAL,
                last_reason TEXT,
                updated_at TEXT NOT NULL
            )
            """,
        ]
        for statement in statements:
            connection.execute(statement)
        connection.commit()
        init_evaluation_table(connection)


def touch_conversation(conversation_id: str) -> None:
    now = _now()
    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO conversations (id, created_at, updated_at) VALUES (?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET updated_at = excluded.updated_at
            """,
            (conversation_id, now, now),
        )
        connection.commit()


def save_message(
    *,
    conversation_id: str,
    role: str,
    modality: str,
    content: str,
    metadata: dict[str, Any] | None = None,
) -> int:
    touch_conversation(conversation_id)
    with db.get_connection() as connection:
        return db.insert_and_get_id(
            connection,
            """
            INSERT INTO messages (conversation_id, role, modality, content, metadata, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                conversation_id,
                role,
                modality,
                content,
                json.dumps(metadata or {}, ensure_ascii=False),
                _now(),
            ),
        )


def update_message_metadata(message_id: int, metadata: dict[str, Any]) -> None:
    with db.get_connection() as connection:
        connection.execute(
            "UPDATE messages SET metadata = ? WHERE id = ?",
            (json.dumps(metadata, ensure_ascii=False), message_id),
        )
        connection.commit()


def get_message(message_id: int) -> dict[str, Any] | None:
    with db.get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM messages WHERE id = ?", (message_id,)
        ).fetchone()
    if row is None:
        return None
    item = dict(row)
    item["metadata"] = json.loads(item["metadata"])
    return item


def get_messages(conversation_id: str, limit: int = 20) -> list[dict[str, Any]]:
    with db.get_connection() as connection:
        rows = connection.execute(
            """
            SELECT * FROM messages
            WHERE conversation_id = ? AND role != 'switch_request'
            ORDER BY id DESC LIMIT ?
            """,
            (conversation_id, limit),
        ).fetchall()
    results = []
    for row in reversed(rows):
        item = dict(row)
        item["metadata"] = json.loads(item["metadata"])
        results.append(item)
    return results


def _excerpt(value: str | None, limit: int) -> str:
    text = " ".join((value or "").split())
    if len(text) > limit:
        return text[: limit - 1].rstrip() + "…"
    return text


def list_conversations(limit: int = 50) -> list[dict[str, Any]]:
    """List saved conversations with a title/preview derived from messages.

    ``eval-`` and ``probe-`` conversations are utility runs (evaluation and
    smoke tests), so they are kept out of the user-facing history list.
    """
    with db.get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                c.id AS id,
                c.created_at AS created_at,
                c.updated_at AS updated_at,
                (
                    SELECT m.content FROM messages m
                    WHERE m.conversation_id = c.id AND m.role = 'user'
                    ORDER BY m.id ASC LIMIT 1
                ) AS title_source,
                (
                    SELECT m.content FROM messages m
                    WHERE m.conversation_id = c.id AND m.role != 'switch_request'
                    ORDER BY m.id DESC LIMIT 1
                ) AS preview_source,
                (
                    SELECT m.modality FROM messages m
                    WHERE m.conversation_id = c.id AND m.role != 'switch_request'
                    ORDER BY m.id DESC LIMIT 1
                ) AS modality
            FROM conversations c
            WHERE SUBSTR(c.id, 1, 5) <> 'eval-'
              AND SUBSTR(c.id, 1, 6) <> 'probe-'
            ORDER BY c.updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        title_source = row["title_source"]
        if not title_source:
            continue
        results.append(
            {
                "conversation_id": str(row["id"]),
                "title": _excerpt(title_source, 70),
                "preview": _excerpt(row["preview_source"] or title_source, 90),
                "modality": row["modality"] or "text",
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
        )
    return results


def get_preference(conversation_id: str) -> str | None:
    with db.get_connection() as connection:
        row = connection.execute(
            """
            SELECT modality FROM preferences WHERE conversation_id = ?
            ORDER BY count DESC, updated_at DESC LIMIT 1
            """,
            (conversation_id,),
        ).fetchone()
    return row["modality"] if row else None


def record_preference(conversation_id: str, modality: str) -> None:
    with db.get_connection() as connection:
        connection.execute(
            db.upsert_preference_sql(),
            (conversation_id, modality, _now()),
        )
        connection.commit()


def get_interaction_state(conversation_id: str) -> dict[str, Any] | None:
    with db.get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM interaction_state WHERE conversation_id = ?",
            (conversation_id,),
        ).fetchone()
    return dict(row) if row else None


def save_interaction_state(
    *,
    conversation_id: str,
    modality: str,
    dissatisfaction_streak: int,
    last_label: str | None = None,
    last_score: float | None = None,
    last_reason: str | None = None,
) -> None:
    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO interaction_state (
                conversation_id, modality, dissatisfaction_streak,
                last_label, last_score, last_reason, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(conversation_id) DO UPDATE SET
                modality = excluded.modality,
                dissatisfaction_streak = excluded.dissatisfaction_streak,
                last_label = excluded.last_label,
                last_score = excluded.last_score,
                last_reason = excluded.last_reason,
                updated_at = excluded.updated_at
            """,
            (
                conversation_id,
                modality,
                max(0, int(dissatisfaction_streak)),
                last_label,
                last_score,
                last_reason,
                _now(),
            ),
        )
        connection.commit()


def set_interaction_modality(
    conversation_id: str, modality: str, *, reset_streak: bool = True
) -> None:
    """Update active modality, optionally preserving the dissatisfaction streak."""
    state = get_interaction_state(conversation_id) or {}
    streak = 0 if reset_streak else int(state.get("dissatisfaction_streak", 0))
    save_interaction_state(
        conversation_id=conversation_id,
        modality=modality,
        dissatisfaction_streak=streak,
        last_label=state.get("last_label"),
        last_score=state.get("last_score"),
        last_reason=state.get("last_reason"),
    )


def build_context_summary(
    conversation_id: str,
    *,
    max_messages: int = 12,
    exclude_message_id: int | None = None,
) -> str:
    """Compose a compact handoff summary for a newly selected modality."""
    messages = get_messages(conversation_id, limit=max_messages)
    if exclude_message_id is not None:
        messages = [m for m in messages if m["id"] != exclude_message_id]
    if not messages:
        return "Belum ada riwayat percakapan pada conversation_id ini."

    lines = []
    for message in messages:
        content = " ".join(message["content"].split())
        if len(content) > 300:
            content = content[:297] + "..."
        lines.append(f"- {message['role']} ({message['modality']}): {content}")
    return (
        "Ringkasan percakapan sebelumnya (untuk kontinuitas saja; jangan mengarang "
        "situasi pengguna yang tidak disebutkan):\n" + "\n".join(lines)
    )
