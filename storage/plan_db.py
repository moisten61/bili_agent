from pathlib import Path
from typing import Any, Dict, List, Optional

from model.model import Plan, Scene

from .base import DEFAULT_PLANNER_DB_PATH, _load_json
from .manager import SQLiteManager
from .tables import (
    GlobalStyleTable,
    LatestRunsTable,
    MessagesTable,
    RunsTable,
    ScenesTable,
    SessionsTable,
)


class PlanDB:
    """High-level interface aggregating individual table helpers."""

    def __init__(self, db_path: str | Path | None = None):
        resolved = Path(db_path) if db_path is not None else DEFAULT_PLANNER_DB_PATH
        self._manager = SQLiteManager(resolved)
        self.sessions = SessionsTable(self._manager)
        self.latest_runs = LatestRunsTable(self._manager)
        self.scenes = ScenesTable(self._manager)
        self.global_styles = GlobalStyleTable(self._manager)
        self.messages = MessagesTable(self._manager)
        self.runs = RunsTable(self._manager)

    @property
    def db_path(self) -> Path:
        return self._manager.db_path

    async def create_session(
        self,
        session_id: str,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        created_at: Optional[int] = None,
    ) -> None:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                await self.sessions.insert(
                    conn, session_id, user_id, metadata, created_at
                )
                await conn.commit()

    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                return await self.sessions.get(conn, session_id)

    async def list_runs(
        self,
        session_id: str,
        *,
        limit: Optional[int] = None,
        order: str = "desc",
    ) -> List[Dict[str, Any]]:
        order_clause = "DESC" if order.lower() == "desc" else "ASC"
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                query = """
                    SELECT run_id, run_data, created_at
                    FROM runs
                    WHERE session_id = ?
                    ORDER BY created_at {order_clause}
                """.format(order_clause=order_clause)
                params: List[Any] = [session_id]
                if limit is not None:
                    query += " LIMIT ?"
                    params.append(limit)
                cursor = await conn.execute(query, params)
                rows = await cursor.fetchall()
                result: List[Dict[str, Any]] = []
                for row in rows:
                    run_data = _load_json(row["run_data"])
                    if isinstance(run_data, dict):
                        result.append(run_data)
                    else:
                        result.append(
                            {"run_id": row["run_id"], "created_at": row["created_at"]}
                        )
                return result

    async def get_last_run(self, session_id: str) -> Optional[Dict[str, Any]]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                run_id = await self.latest_runs.get(session_id, conn)
                if not run_id:
                    return None
                cursor = await conn.execute(
                    """
                    SELECT run_id, run_data, created_at
                    FROM runs
                    WHERE session_id = ? AND run_id = ?
                    """,
                    (session_id, run_id),
                )
                row = await cursor.fetchone()
                if row is None:
                    return {"run_id": run_id, "created_at": None}
                run_data = _load_json(row["run_data"])
                if isinstance(run_data, dict):
                    return run_data
                return {"run_id": row["run_id"], "created_at": row["created_at"]}

    async def get_messages_by_run_id(self, run_id: str) -> List[Dict[str, Any]]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                cursor = await conn.execute(
                    """
                    SELECT session_id
                    FROM runs
                    WHERE run_id = ?
                    LIMIT 1
                    """,
                    (run_id,),
                )
                row = await cursor.fetchone()
                if row is None:
                    cursor = await conn.execute(
                        """
                        SELECT session_id
                        FROM messages
                        WHERE run_id = ?
                        LIMIT 1
                        """,
                        (run_id,),
                    )
                    row = await cursor.fetchone()
                if row is None:
                    return []
                session_id = row["session_id"]
                return await self.messages.fetch_all(conn, session_id, run_id)

    async def get_session_id_by_run_id(self, run_id: str) -> Optional[str]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                cursor = await conn.execute(
                    """
                    SELECT session_id
                    FROM runs
                    WHERE run_id = ?
                    LIMIT 1
                    """,
                    (run_id,),
                )
                row = await cursor.fetchone()
                if row is not None:
                    return row["session_id"]
                cursor = await conn.execute(
                    """
                    SELECT session_id
                    FROM messages
                    WHERE run_id = ?
                    LIMIT 1
                    """,
                    (run_id,),
                )
                row = await cursor.fetchone()
                if row is not None:
                    return row["session_id"]
                return None

    async def get_run_data(
        self,
        session_id: str,
        run_id: str,
    ) -> Optional[Dict[str, Any]]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                return await self.runs.fetch_run_data(conn, session_id, run_id)

    async def save_run_data(
        self,
        session_id: str,
        run_id: str,
        run_dict: Dict[str, Any],
    ) -> None:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                await self.runs.update_run_data(conn, session_id, run_id, run_dict)
                await conn.commit()

    async def save_plan(
        self,
        session_id: str,
        run_id: str,
        plan: Plan,
    ) -> None:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                await self.latest_runs.set(conn, session_id, run_id)
                await self.scenes.replace_plan(conn, session_id, run_id, plan.scenes)
                await self.global_styles.upsert(
                    conn,
                    session_id,
                    run_id,
                    plan.global_style or "",
                )
                await conn.commit()

    async def get_plan(
        self,
        session_id: str,
        run_id: str,
    ) -> Optional[Plan]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                scenes = await self.scenes.fetch_plan(conn, session_id, run_id)
                if not scenes:
                    return None

                global_style = await self.global_styles.fetch(conn, session_id, run_id)
                if global_style is None:
                    global_style = ""

        return Plan(
            global_style=global_style,
            scenes=[scene.model_copy(deep=True) for scene in scenes],
        )

    async def get_global_style(
        self,
        session_id: str,
        run_id: str,
    ) -> Optional[str]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                return await self.global_styles.fetch(conn, session_id, run_id)

    async def save_global_style(
        self,
        session_id: str,
        run_id: str,
        global_style: str,
    ) -> None:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                await self.latest_runs.set(conn, session_id, run_id)
                await self.global_styles.upsert(conn, session_id, run_id, global_style)
                await conn.commit()

    async def update_scene(
        self,
        session_id: str,
        run_id: str,
        scene_index: int,
        scene: Scene,
    ) -> None:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                await self.scenes.upsert_scene(
                    conn, session_id, run_id, scene_index, scene
                )
                await conn.commit()

    async def get_scene(
        self,
        session_id: str,
        run_id: str,
        scene_index: int,
    ) -> Optional[Scene]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                return await self.scenes.fetch_scene(
                    conn, session_id, run_id, scene_index
                )

    async def get_messages(
        self,
        session_id: str,
        run_id: str,
    ) -> List[Dict[str, Any]]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                return await self.messages.fetch_all(conn, session_id, run_id)

    async def save_messages(
        self,
        session_id: str,
        run_id: str,
        messages: List[Dict[str, Any]],
    ) -> None:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                await self.messages.save_many(conn, session_id, run_id, messages)
                await conn.commit()

    async def save_run(
        self,
        session_id: str,
        run_id: str,
        previous_run_id: Optional[str] = None,
        created_at: Optional[int] = None,
    ) -> None:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                await self.runs.insert(
                    conn, session_id, run_id, previous_run_id, created_at
                )
                await conn.commit()

    async def get_latest_run_id(self, session_id: str) -> Optional[str]:
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                return await self.latest_runs.get(session_id, conn)

    async def initialize_run(
        self,
        session_id: str,
        run_id: str,
        previous_run_id: Optional[str] = None,
    ) -> None:
        """
        Ensure a run placeholder exists so downstream readers can observe the run immediately.
        """
        async with self._manager.lock:
            async with self._manager.connection() as conn:
                await self.latest_runs.set(conn, session_id, run_id)
                await self.runs.insert(conn, session_id, run_id, previous_run_id, None)
                await conn.commit()
