from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Set

from agno.run import RunContext
from pydantic import BaseModel, Field

from model.model import Scene
from storage.storage import fetch_script_events, store_script_event


class EventType:
    """Canonical event type names (three segment format)."""

    RUNTIME_SCENE_PROGRESS_UPDATED = "runtime_scene.progress.updated"
    RUNTIME_AGENT_STREAM_OUTPUT = "runtime_agent.stream.output"

    WORKFLOW_PLAN_CREATE_COMPLETED = "workflow_plan.create.completed"
    WORKFLOW_PLAN_EDIT_COMPLETED = "workflow_plan.edit.completed"
    WORKFLOW_SCENES_EXECUTION_COMPLETED = "workflow_scenes.execution.completed"

    PLAN_AGENT_CREATE_COMPLETED = "plan_agent.create.completed"
    PLAN_AGENT_EDIT_COMPLETED = "plan_agent.edit.completed"
    PLAN_AGENT_REBUILD_COMPLETED = "plan_agent.rebuild.completed"
    VIDEO_AGENT_RUN_COMPLETED = "video_agent.run.completed"

    ALL_AGENT_RUN_COMPLETED = "all_agents.run.completed"


class Event(BaseModel):
    event_type: str
    scene_index: Optional[int] = None
    scene: Optional[Scene] = None
    run_id: str = ""
    session_id: str = ""
    is_finish: bool = False
    extras: Dict[str, Any] = Field(default_factory=dict)

    def to_payload(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "scene_index": self.scene_index,
            "session_id": self.session_id,
        }
        if self.scene is not None:
            payload["scene"] = self.scene.model_dump(mode="json")
        payload.update(self.extras)
        return payload


async def record_runtime_event(
    *,
    run_id: str,
    event_type: str,
    session_id: Optional[str] = None,
    is_finish: bool = False,
    payload: Optional[Dict[str, Any]] = None,
    include_metadata: bool = True,
) -> int:
    """
    Persist a runtime event into the shared SQLite-backed script_events table.

    Args:
        run_id: Identifier for the active run.
        event_type: Event classifier string.
        session_id: Optional project identifier associated with the run.
        is_finish: Whether this event marks a terminal condition.
        payload: Additional payload fields to merge into the stored record.

    Returns:
        Inserted script_events.event_id for downstream polling cursors.
    """
    record: Dict[str, Any] = {}
    if include_metadata:
        record["ts"] = datetime.now(timezone.utc).timestamp()
        if session_id is not None:
            record["session_id"] = session_id
    if payload:
        record.update(payload)
    return await asyncio.to_thread(
        store_script_event,
        run_id=run_id,
        payload=record,
        event_type=event_type,
        is_finish=is_finish,
    )


class EventEmitter:
    """Helper for emitting runtime events bound to a specific run/project."""

    async def emit(
        self,
        event_type: str,
        run_context: RunContext,
        *,
        is_finish: bool = False,
        payload: Optional[Dict[str, Any]] = None,
    ) -> int:
        return await record_runtime_event(
            run_id=run_context.session_state["current_run_id"],
            session_id=run_context.session_id,
            event_type=event_type,
            is_finish=is_finish,
            payload=payload,
        )


class EventQueue:
    async def push(self, event: Event, run_context: RunContext) -> None:
        payload = event.to_payload()
        await record_runtime_event(
            run_id=run_context.session_state["current_run_id"],
            event_type=event.event_type,
            session_id=event.session_id or None,
            is_finish=event.is_finish,
            payload=payload,
        )

    async def get_events(
        self,
        last_event_id: int = -1,
        *,
        event_types: Optional[Sequence[str]] = None,
        run_id: str,
    ) -> tuple[List[Event], int]:
        """
        Fetch events newer than last_event_id for the queue's run.
        Returns the new events and the latest event_id processed.
        """
        type_filter: Optional[Set[str]] = set(event_types) if event_types else None
        after_event_id = last_event_id if last_event_id >= 0 else None
        rows = await asyncio.to_thread(
            fetch_script_events, run_id=run_id, after_event_id=after_event_id
        )

        events: List[Event] = []
        latest_id = last_event_id
        for row in rows:
            row_event_type = row.get("event_type")
            if type_filter is not None and row_event_type not in type_filter:
                continue

            payload = row.get("payload") or {}
            if not isinstance(payload, dict):
                continue

            scene_data = payload.get("scene")
            scene: Optional[Scene] = None
            if isinstance(scene_data, dict):
                try:
                    scene = Scene.model_validate(scene_data)
                except Exception:
                    scene = None

            extras = {
                key: value
                for key, value in payload.items()
                if key not in {"event_id", "scene_index", "session_id", "scene"}
            }

            event = Event(
                event_id=str(payload.get("event_id") or row.get("event_id")),
                scene_index=payload.get("scene_index"),
                scene=scene,
                run_id=str(row.get("run_id", "")),
                session_id=payload.get("session_id", ""),
                event_type=row_event_type or EventType.RUNTIME_SCENE_PROGRESS_UPDATED,
                is_finish=row.get("is_finish", False),
                extras=extras,
            )
            events.append(event)
            row_event_id = row.get("event_id")
            if isinstance(row_event_id, int):
                latest_id = max(latest_id, row_event_id)

        return events, latest_id
