from typing import Any, Dict, List

import aiosqlite

from ..manager import SQLiteManager


class MessagesTable:
    """Message persistence primitives."""

    def __init__(self, manager: SQLiteManager):
        self._manager = manager

    async def save_many(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
        messages: List[Dict[str, Any]],
    ) -> None:
        for msg in messages:
            await conn.execute(
                """
                INSERT INTO messages (message_id, session_id, run_id, content, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    msg["message_id"],
                    session_id,
                    run_id,
                    msg["content"],
                    int(msg["created_at"]),
                ),
            )

    async def fetch_all(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
    ) -> List[Dict[str, Any]]:
        cursor = await conn.execute(
            """
            SELECT message_id, content, created_at
            FROM messages
            WHERE run_id = ? AND session_id = ?
            ORDER BY created_at ASC
            """,
            (run_id, session_id),
        )
        rows = await cursor.fetchall()
        return [
            {
                "message_id": row["message_id"],
                "content": row["content"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
