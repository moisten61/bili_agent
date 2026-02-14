import time
from typing import Any, Dict, Optional

import aiosqlite

from ..base import _dump_json, _load_json
from ..manager import SQLiteManager


class RunsTable:
    """Run metadata persistence primitives."""

    def __init__(self, manager: SQLiteManager):
        self._manager = manager

    async def insert(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
        previous_run_id: Optional[str],
        created_at: Optional[int],
    ) -> None:
        timestamp = created_at if created_at is not None else int(time.time())
        await conn.execute(
            """
            INSERT INTO runs (run_id, session_id, previous_run_id, run_data, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(run_id, session_id)
            DO UPDATE SET
                previous_run_id = excluded.previous_run_id,
                run_data = COALESCE(excluded.run_data, runs.run_data),
                created_at = excluded.created_at
            """,
            (
                run_id,
                session_id,
                previous_run_id or "",
                None,
                timestamp,
            ),
        )

    async def update_run_data(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
        run_data: Dict[str, Any],
    ) -> None:
        payload = _dump_json(run_data)
        await conn.execute(
            """
            UPDATE runs
            SET run_data = ?
            WHERE run_id = ? AND session_id = ?
            """,
            (payload, run_id, session_id),
        )

    async def fetch_run_data(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
    ) -> Optional[Dict[str, Any]]:
        cursor = await conn.execute(
            """
            SELECT run_data
            FROM runs
            WHERE run_id = ? AND session_id = ?
            """,
            (run_id, session_id),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return _load_json(row["run_data"])
