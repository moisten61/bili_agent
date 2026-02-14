import asyncio
from abc import ABC, abstractmethod

from runtime.event import Event, EventQueue, EventType


class EventHandler(ABC):
    @abstractmethod
    async def on_events(self, events: list[Event], is_finish: bool):
        pass


class Monitor:
    _queue: EventQueue
    _event_handler: EventHandler
    _last_index: int
    _run_id: str
    _session_id: str

    def __init__(
        self,
        queue: EventQueue,
        event_handler: EventHandler,
        run_id: str,
        session_id: str,
    ):
        self._queue = queue
        self._event_handler = event_handler
        self._last_index = -1
        self._run_id = run_id
        self._session_id = session_id

    async def start(self):
        finished = False
        while not finished:
            finished = await self._process_events()
            if finished:
                break

            await asyncio.sleep(1)

    async def _process_events(self) -> bool:
        events, self._last_index = await self._queue.get_events(
            self._last_index,
            event_types=[EventType.RUNTIME_SCENE_PROGRESS_UPDATED],
            run_id=self._run_id,
        )
        is_finish = any(event.is_finish for event in events)
        await self._event_handler.on_events(events, is_finish)
        return is_finish
