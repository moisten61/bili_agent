"""
Core run management primitives used by the chat server.

This module isolates agent execution and event persistence so it can be reused
independently from any specific HTTP transport.
"""

import asyncio
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from agno.run import RunStatus

from runtime.event import EventType, record_runtime_event
from storage.storage import PlanDB, fetch_script_events


class RunNotFoundError(Exception):
    """Raised when the requested run_id is unknown."""


class RunAlreadyExistsError(Exception):
    """Raised when attempting to reuse an existing run_id."""


class RunManager:
    """Coordinate agent execution, persistence, and status tracking."""

    def __init__(
        self,
        storage_dir: Path,
    ):
        self.storage_dir = storage_dir
        self.storage = PlanDB()
        self.storage_dir.mkdir(parents=True, exist_ok=True)

        self._tasks: Dict[str, asyncio.Task] = {}
        self._tasks_guard = asyncio.Lock()
        self._sequence: Dict[str, int] = {}
        self._status: Dict[str, RunStatus] = {}
        self._status_guard = asyncio.Lock()
        self._context_guard = asyncio.Lock()

    async def create_run(
        self,
        *,
        prompt: str | None,
        session_id: str | None,
        script: str | None,
        preference: str | None,
        previous_run_id: str | None = None,
    ) -> tuple[str, str]:
        from runtime import trace

        run_id = uuid.uuid4().hex
        if not session_id:
            raise ValueError("session_id is required to create a run")
        async with self._status_guard:
            self._status[run_id] = RunStatus.pending
        self._sequence[run_id] = 0

        # Save run to database
        await self.storage.save_run(
            session_id=session_id,
            run_id=run_id,
            previous_run_id=previous_run_id,
        )

        trace_id = trace.generate_trace_id()

        task = asyncio.create_task(
            self._execute_run(
                run_id=run_id,
                prompt=prompt,
                script=script,
                preference=preference,
                previous_run_id=previous_run_id,
                session_id=session_id,
                trace_id=trace_id,
            ),
            name=f"agent-run-{run_id}",
        )

        async with self._tasks_guard:
            self._tasks[run_id] = task

        task.add_done_callback(
            lambda _task: asyncio.create_task(self._cleanup_run(run_id))
        )
        return run_id, f"{trace_id:032x}"

    async def _cleanup_run(self, run_id: str) -> None:
        async with self._tasks_guard:
            self._tasks.pop(run_id, None)

    async def cancel_run(self, run_id: str) -> bool:
        """
        Cancel a running task by run_id.

        Args:
            run_id: The ID of the run to cancel

        Returns:
            bool: True if the task was cancelled, False if it was already completed/cancelled

        Raises:
            RunNotFoundError: If the run_id doesn't exist
        """
        if run_id not in self._status:
            raise RunNotFoundError(run_id)

        async with self._tasks_guard:
            task = self._tasks.get(run_id)

        if task is None:
            # Task already completed or cleaned up
            return False

        if task.done():
            # Task already finished
            return False

        # Cancel the task
        task.cancel()
        await self._set_status(run_id, RunStatus.cancelled)
        return True

    def get_status(self, run_id: str) -> RunStatus:
        if run_id not in self._status:
            raise RunNotFoundError(run_id)
        return self._status[run_id]

    async def _set_status(self, run_id: str, status: RunStatus) -> None:
        async with self._status_guard:
            self._status[run_id] = status

    async def get_events(
        self, run_id: str, after: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        rows = await asyncio.to_thread(
            fetch_script_events,
            run_id,
            after_event_id=after if after is not None else None,
        )

        if run_id not in self._status and not rows:
            raise RunNotFoundError(run_id)

        events: List[Dict[str, Any]] = []
        for row in rows:
            payload = row.get("payload") or {}
            if not isinstance(payload, dict):
                payload = {"raw": payload}

            record: Dict[str, Any] = {
                "run_id": row.get("run_id", run_id),
                "sequence": row.get("event_id"),
                "event_type": row.get("event_type"),
                "is_finish": row.get("is_finish", False),
            }

            created_at = row.get("created_at")
            if isinstance(created_at, (int, float)):
                record["timestamp"] = datetime.fromtimestamp(
                    created_at, tz=timezone.utc
                ).isoformat()

            record.update(payload)
            events.append(record)

        return events

    async def _copy_scenes_from_previous_run(
        self,
        *,
        plan_db: Any,
        session_id: str,
        previous_run_id: str,
        current_run_id: str,
    ) -> None:
        """
        Copy all scenes from previous_run_id to current_run_id.

        Args:
            plan_db: PlanDB instance
            session_id: Session ID
            previous_run_id: Source run ID to copy scenes from
            current_run_id: Target run ID to copy scenes to
        """
        try:
            # Fetch scenes from previous run
            previous_plan = await plan_db.get_plan(session_id, previous_run_id)
            if previous_plan and previous_plan.scenes:
                # Copy scenes to current run, updating the run_id
                from model.model import Plan

                current_plan = Plan(
                    global_style=previous_plan.global_style or "",
                    scenes=[
                        scene.model_copy(deep=True) for scene in previous_plan.scenes
                    ],
                )

                # Save to current run
                await plan_db.save_plan(session_id, current_run_id, current_plan)
                print(
                    f"[RunManager] Copied {len(previous_plan.scenes)} scenes "
                    f"from run {previous_run_id} to {current_run_id}"
                )
            else:
                print(
                    f"[RunManager] No scenes found in previous run {previous_run_id}, "
                    "skipping copy"
                )
        except Exception as exc:
            print(
                f"[RunManager] Failed to copy scenes from {previous_run_id} "
                f"to {current_run_id}: {exc}"
            )

    # def create_workflow(self) -> AgentWorkflow:
    #     try:
    #         from runtime.event import EventQueue
    #         from storage.storage import PlanDB

    #         plan_db = PlanDB()

    #         return AgentWorkflow(
    #             db=plan_db,
    #             queue=EventQueue(),
    #             emitter=EventEmitter(),
    #             previous_run_id="",
    #         )
    #     except Exception as exc:  # pragma: no cover - used for runtime diagnostics
    #         print(f"[RunManager] create_workflow failed: {exc}")

    async def _execute_run(
        self,
        *,
        run_id: str,
        prompt: str | None,
        script: str | None,
        preference: str | None,
        previous_run_id: str | None = None,
        session_id: str,
        trace_id: int | None = None,
    ) -> None:
        from agent.agent import new_agent
        from runtime import trace

        # 为这个 run 设置 trace context
        async with trace.trace_context(response_id=run_id, trace_id=trace_id):
            await self._set_status(run_id, RunStatus.running)
            from storage.storage import PlanDB

            status = RunStatus.running
            try:
                plan_db = PlanDB()
                await plan_db.initialize_run(
                    session_id=session_id,
                    run_id=run_id,
                    previous_run_id=previous_run_id,
                )

                # Copy scenes from previous_run_id to current run_id if previous_run_id exists
                if previous_run_id:
                    await self._copy_scenes_from_previous_run(
                        plan_db=plan_db,
                        session_id=session_id,
                        previous_run_id=previous_run_id,
                        current_run_id=run_id,
                    )

                # event_queue = EventQueue()
                # agent = AgentWorkflow(
                #     db=plan_db,
                #     queue=event_queue,
                #     emitter=EventEmitter(),
                #     previous_run_id=previous_run_id,
                # ).create_workflow()

                agent = new_agent(session_id=session_id, run_id=run_id, db=plan_db)

                async for run_output_event in agent.arun(
                    input=prompt or "",
                    stream=True,
                    stream_events=True,
                    run_id=run_id,
                    session_id=session_id,
                    session_state={
                        "current_run_id": run_id,
                        "previous_run_id": previous_run_id,
                    },
                ):
                    await self._handle_agent_event(run_output_event, run_id, session_id)

                status = RunStatus.completed
                await self._set_status(run_id, status)
            except Exception as exc:  # pragma: no cover - used for runtime diagnostics
                status = RunStatus.error
                await self._set_status(run_id, status)
                from traceback import format_exc

                print(f"[RunManager] Run {run_id} failed: {exc}\\n{format_exc()}")
            finally:
                try:
                    plan_db = PlanDB()
                    run_dict = await self._build_run_dict(run_id, session_id=session_id)
                    if run_dict:
                        run_dict["status"] = status.value
                        await plan_db.save_run_data(session_id, run_id, run_dict)
                except Exception as exc:  # pragma: no cover - best effort persistence
                    print(f"[RunManager] Persist run_data failed for {run_id}: {exc}")

                print(f"[RunManager] Run {run_id} finished")
                await record_runtime_event(
                    run_id=run_id,
                    event_type=EventType.ALL_AGENT_RUN_COMPLETED,
                    session_id=session_id,
                    is_finish=True,
                    payload={"message": "Run completed"},
                )

    async def _handle_agent_event(
        self,
        run_output_event: Any,
        run_id: str,
        session_id: str,
    ) -> None:
        payload = self._serialize_event(run_output_event)
        if not isinstance(payload, dict):
            payload = {"value": payload}
        payload.setdefault("run_id", run_id)
        payload.setdefault("session_id", session_id)
        event_name = payload.get("event") or getattr(run_output_event, "event", None)
        event_type = (
            str(event_name) if event_name else EventType.RUNTIME_AGENT_STREAM_OUTPUT
        )
        await record_runtime_event(
            run_id=run_id,
            session_id=session_id,
            event_type=event_type,
            payload=payload,
            include_metadata=False,
        )

    async def _build_run_dict(self, run_id: str, *, session_id: str) -> Dict[str, Any]:
        rows = await asyncio.to_thread(fetch_script_events, run_id, after_event_id=None)
        events: List[Dict[str, Any]] = []
        tools: List[Dict[str, Any]] = []
        agent_id = ""
        agent_name = ""
        user_id = ""
        parent_run_id = ""
        content: Any = None
        content_type = "str"
        reasoning_content: Any = None
        reasoning_steps: Any = None
        reasoning_messages: Any = None
        references: Any = None
        citations: Any = None
        images: Any = None
        videos: Any = None
        audio: Any = None
        files: Any = None
        response_audio: Any = None
        session_state: Any = None
        created_at: int | None = None

        for row in rows:
            payload = row.get("payload") or {}
            if not isinstance(payload, dict):
                payload = {"value": payload}
            event_dict = payload
            events.append(event_dict)

            if not agent_id and event_dict.get("agent_id"):
                agent_id = str(event_dict.get("agent_id") or "")
            if not agent_name and event_dict.get("agent_name"):
                agent_name = str(event_dict.get("agent_name") or "")
            if not user_id and event_dict.get("user_id"):
                user_id = str(event_dict.get("user_id") or "")
            if not parent_run_id and event_dict.get("parent_run_id"):
                parent_run_id = str(event_dict.get("parent_run_id") or "")
            if created_at is None and event_dict.get("created_at") is not None:
                created_at = int(event_dict.get("created_at"))

            if event_dict.get("tool"):
                tool = event_dict.get("tool")
                if isinstance(tool, dict):
                    tools.append(tool)
            if event_dict.get("tools"):
                tools_list = event_dict.get("tools")
                if isinstance(tools_list, list):
                    for tool in tools_list:
                        if isinstance(tool, dict):
                            tools.append(tool)

            if event_dict.get("reasoning_content") is not None:
                reasoning_content = event_dict.get("reasoning_content")
            if event_dict.get("reasoning_steps") is not None:
                reasoning_steps = event_dict.get("reasoning_steps")
            if event_dict.get("reasoning_messages") is not None:
                reasoning_messages = event_dict.get("reasoning_messages")
            if event_dict.get("citations") is not None:
                citations = event_dict.get("citations")
            if event_dict.get("references") is not None:
                references = event_dict.get("references")
            if event_dict.get("session_state") is not None:
                session_state = event_dict.get("session_state")
            if event_dict.get("images") is not None:
                images = event_dict.get("images")
            if event_dict.get("videos") is not None:
                videos = event_dict.get("videos")
            if event_dict.get("audio") is not None:
                audio = event_dict.get("audio")
            if event_dict.get("files") is not None:
                files = event_dict.get("files")
            if event_dict.get("response_audio") is not None:
                response_audio = event_dict.get("response_audio")
            if event_dict.get("content") is not None:
                content = event_dict.get("content")
            if event_dict.get("content_type") is not None:
                content_type = event_dict.get("content_type") or content_type

        if created_at is None:
            created_at = int(time.time())

        stored_messages = await self.storage.get_messages_by_run_id(run_id)
        messages: List[Dict[str, Any]] = []
        for msg in stored_messages:
            messages.append(
                {
                    "id": msg.get("message_id"),
                    "content": msg.get("content"),
                    "from_history": False,
                    "stop_after_tool_call": False,
                    "role": "user",
                    "created_at": msg.get("created_at"),
                }
            )

        if content is not None:
            assistant_message: Dict[str, Any] = {
                "content": content,
                "from_history": False,
                "stop_after_tool_call": False,
                "role": "assistant",
                "created_at": created_at,
            }
            messages.append(assistant_message)

        return {
            "run_id": run_id,
            "parent_run_id": parent_run_id,
            "agent_id": agent_id,
            "agent_name": agent_name,
            "user_id": user_id,
            "session_id": session_id,
            "content": content,
            "content_type": content_type,
            "reasoning_content": reasoning_content,
            "reasoning_steps": reasoning_steps,
            "reasoning_messages": reasoning_messages,
            "messages": messages or None,
            "tools": tools or None,
            "events": events or None,
            "references": references,
            "citations": citations,
            "session_state": session_state,
            "images": images,
            "videos": videos,
            "audio": audio,
            "files": files,
            "response_audio": response_audio,
            "created_at": created_at,
        }

    @staticmethod
    def _serialize_event(event_obj: Any) -> Dict[str, Any]:
        def _to_serializable(value: Any) -> Any:
            if hasattr(value, "model_dump"):
                try:
                    return value.model_dump(mode="json")
                except TypeError:
                    return value.model_dump()
            if isinstance(value, dict):
                return {k: _to_serializable(v) for k, v in value.items()}
            if isinstance(value, (list, tuple, set)):
                return [_to_serializable(v) for v in value]
            if isinstance(value, (str, int, float, bool)) or value is None:
                return value
            return str(value)

        if hasattr(event_obj, "model_dump"):
            try:
                return _to_serializable(event_obj.model_dump(mode="json"))
            except TypeError:
                return _to_serializable(event_obj.model_dump())
        if hasattr(event_obj, "dict"):
            return _to_serializable(event_obj.dict())
        if hasattr(event_obj, "__dict__"):
            return {k: _to_serializable(v) for k, v in event_obj.__dict__.items()}
        return {"value": str(event_obj)}
