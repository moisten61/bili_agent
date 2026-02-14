import time
from typing import Any, Dict, Optional

import aiosqlite

from ..base import _dump_json, _load_json
from ..manager import SQLiteManager


class SessionsTable:
    """Session persistence primitives.

    Stores minimal session metadata for lookup and UI gating.
    """

    def __init__(self, manager: SQLiteManager):
        self._manager = manager

    async def insert(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        user_id: Optional[str],
        metadata: Optional[Dict[str, Any]],
        created_at: Optional[int],
    ) -> None:
        timestamp = created_at if created_at is not None else int(time.time())
        payload = _dump_json(metadata) if metadata is not None else None
        await conn.execute(
            """
            INSERT INTO sessions (session_id, user_id, metadata, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(session_id)
            DO UPDATE SET
                user_id = excluded.user_id,
                metadata = excluded.metadata,
                created_at = excluded.created_at
            """,
            (session_id, user_id, payload, timestamp),
        )

    async def get(
        self, conn: aiosqlite.Connection, session_id: str
    ) -> Optional[Dict[str, Any]]:
        cursor = await conn.execute(
            """
            SELECT session_id, user_id, metadata, created_at
            FROM sessions
            WHERE session_id = ?
            """,
            (session_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return {
            "session_id": row["session_id"],
            "user_id": row["user_id"],
            "metadata": _load_json(row["metadata"]),
            "created_at": row["created_at"],
        }
