import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

import aiosqlite

from .base import BASE_SCHEMA_SQL, SCRIPT_EVENTS_SCHEMA_SQL, VIDEO_CLIPS_SCHEMA_SQL


class SQLiteManager:
    """Manage shared resources for a SQLite database."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()
        self._init_lock = asyncio.Lock()
        self._initialized = False

    @property
    def lock(self) -> asyncio.Lock:
        return self._lock

    async def _open_connection(self) -> aiosqlite.Connection:
        conn = await aiosqlite.connect(self.db_path)
        conn.row_factory = aiosqlite.Row
        return conn

    async def ensure_initialized(self) -> None:
        if self._initialized:
            return

        async with self._init_lock:
            if self._initialized:
                return

            conn = await self._open_connection()
            try:
                await conn.execute("PRAGMA journal_mode=WAL;")
                for statement in BASE_SCHEMA_SQL:
                    await conn.execute(statement)
                for statement in SCRIPT_EVENTS_SCHEMA_SQL:
                    await conn.execute(statement)
                for statement in VIDEO_CLIPS_SCHEMA_SQL:
                    await conn.execute(statement)
                await conn.commit()
            finally:
                await conn.close()

            self._initialized = True

    @asynccontextmanager
    async def connection(self) -> AsyncIterator[aiosqlite.Connection]:
        await self.ensure_initialized()
        conn = await self._open_connection()
        try:
            yield conn
        finally:
            await conn.close()
