from typing import Dict, Optional

import aiosqlite

from ..manager import SQLiteManager


class LatestRunsTable:
    """Cache and persistence helpers for the latest run per project."""

    def __init__(self, manager: SQLiteManager):
        self._manager = manager
        self._cache: Dict[str, str] = {}

    async def set(
        self, conn: aiosqlite.Connection, session_id: str, run_id: str
    ) -> None:
        self._cache[session_id] = run_id
        await conn.execute(
            """
            INSERT INTO latest_runs (session_id, run_id)
            VALUES (?, ?)
            ON CONFLICT(session_id)
            DO UPDATE SET run_id = excluded.run_id
            """,
            (session_id, run_id),
        )

    async def get(
        self,
        session_id: str,
        conn: Optional[aiosqlite.Connection] = None,
    ) -> Optional[str]:
        cached = self._cache.get(session_id)
        if cached:
            return cached

        if conn is not None:
            cursor = await conn.execute(
                """
                SELECT run_id
                FROM latest_runs
                WHERE session_id = ?
                """,
                (session_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                return None
            run_id = row["run_id"]
            if run_id:
                self._cache[session_id] = run_id
            return run_id

        async with self._manager.connection() as owned_conn:
            cursor = await owned_conn.execute(
                """
                SELECT run_id
                FROM latest_runs
                WHERE session_id = ?
                """,
                (session_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                return None
            run_id = row["run_id"]
            if run_id:
                self._cache[session_id] = run_id
            return run_id
