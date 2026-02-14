from typing import Any, List, Optional

import aiosqlite

from model.model import Scene

from ..base import _dump_json, _load_json
from ..manager import SQLiteManager


class ScenesTable:
    """Scene persistence primitives."""

    def __init__(self, manager: SQLiteManager):
        self._manager = manager

    @staticmethod
    def _serialize_scene(scene: Scene) -> str:
        return _dump_json(scene.model_dump(mode="json"))

    @staticmethod
    def _hydrate_scene(payload: Any) -> Optional[Scene]:
        if not isinstance(payload, dict):
            return None
        return Scene.model_validate(payload)

    async def replace_plan(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
        scenes: List[Scene],
    ) -> None:
        await conn.execute(
            """
            DELETE FROM scenes
            WHERE run_id = ? AND session_id = ?
            """,
            (run_id, session_id),
        )

        for scene in scenes:
            await conn.execute(
                """
                INSERT INTO scenes (run_id, session_id, scene_number, data)
                VALUES (?, ?, ?, ?)
                """,
                (
                    run_id,
                    session_id,
                    int(scene.scene_number),
                    self._serialize_scene(scene),
                ),
            )

    async def upsert_scene(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
        scene_index: int,
        scene: Scene,
    ) -> None:
        await conn.execute(
            """
            INSERT INTO scenes (run_id, session_id, scene_number, data)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(run_id, session_id, scene_number)
            DO UPDATE SET data = excluded.data
            """,
            (
                run_id,
                session_id,
                int(scene_index),
                self._serialize_scene(scene),
            ),
        )

    async def fetch_plan(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
    ) -> List[Scene]:
        cursor = await conn.execute(
            """
            SELECT data
            FROM scenes
            WHERE run_id = ? AND session_id = ?
            ORDER BY scene_number ASC
            """,
            (run_id, session_id),
        )
        rows = await cursor.fetchall()
        scenes: List[Scene] = []
        for row in rows:
            payload = _load_json(row["data"])
            scene = self._hydrate_scene(payload)
            if scene is not None:
                scenes.append(scene)
        return scenes

    async def fetch_scene(
        self,
        conn: aiosqlite.Connection,
        session_id: str,
        run_id: str,
        scene_index: int,
    ) -> Optional[Scene]:
        cursor = await conn.execute(
            """
            SELECT data
            FROM scenes
            WHERE run_id = ? AND session_id = ? AND scene_number = ?
            """,
            (run_id, session_id, int(scene_index)),
        )
        row = await cursor.fetchone()
        if row is None:
            return None

        payload = _load_json(row["data"])
        scene = self._hydrate_scene(payload)
        if scene is None:
            return None
        return scene.model_copy(deep=True)
