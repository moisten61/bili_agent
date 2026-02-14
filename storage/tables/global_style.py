from typing import Optional

import aiosqlite

from ..manager import SQLiteManager


class GlobalStyleTable:
    """Global style persistence primitives."""

    def __init__(self, manager: SQLiteManager):
        self._manager = manager

    async def upsert(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
        global_style: str,
    ) -> None:
        await conn.execute(
            """
            INSERT INTO global_style (run_id, session_id, data)
            VALUES (?, ?, ?)
            ON CONFLICT(run_id, session_id)
            DO UPDATE SET data = excluded.data
            """,
            (
                run_id,
                session_id,
                global_style,
            ),
        )

    async def fetch(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
    ) -> Optional[str]:
        cursor = await conn.execute(
            """
            SELECT data
            FROM global_style
            WHERE run_id = ? AND session_id = ?
            """,
            (run_id, session_id),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        value = row["data"]
        return value if value else None
