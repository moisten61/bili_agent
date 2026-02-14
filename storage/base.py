import json
import sqlite3
from pathlib import Path
from typing import Any, Tuple

DEFAULT_PLANNER_DB_PATH = (
    Path(__file__).resolve().parent.parent / "samples" / "planner.db"
)

BASE_SCHEMA_SQL: Tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS sessions (
        session_id TEXT NOT NULL,
        user_id TEXT,
        metadata TEXT,
        created_at INTEGER NOT NULL,
        PRIMARY KEY (session_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS scenes (
        run_id TEXT NOT NULL,
        session_id TEXT NOT NULL,
        scene_number INTEGER NOT NULL,
        data TEXT NOT NULL,
        PRIMARY KEY (run_id, session_id, scene_number)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS global_style (
        run_id TEXT NOT NULL,
        session_id TEXT NOT NULL,
        data TEXT NOT NULL,
        PRIMARY KEY (run_id, session_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS latest_runs (
        session_id TEXT NOT NULL,
        run_id TEXT NOT NULL,
        PRIMARY KEY (session_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS messages (
        message_id TEXT NOT NULL,
        session_id TEXT NOT NULL,
        run_id TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at INTEGER NOT NULL,
        PRIMARY KEY (message_id)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_messages_run
    ON messages(run_id, session_id, created_at)
    """,
    """
    CREATE TABLE IF NOT EXISTS runs (
        run_id TEXT NOT NULL,
        session_id TEXT NOT NULL,
        previous_run_id TEXT,
        run_data TEXT,
        created_at INTEGER NOT NULL,
        PRIMARY KEY (run_id, session_id)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_runs_project
    ON runs(session_id, created_at)
    """,
)

SCRIPT_EVENTS_SCHEMA_SQL: Tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS script_events (
        event_id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        event_type TEXT NOT NULL,
        payload TEXT NOT NULL,
        created_at REAL NOT NULL,
        is_finish INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_script_events_run
    ON script_events(run_id, event_id)
    """,
)

VIDEO_CLIPS_SCHEMA_SQL: Tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS video_clips (
        clip_id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        clip_number TEXT NOT NULL,
        duration_ms INTEGER NOT NULL,
        text TEXT NOT NULL,
        thumbnail_url TEXT,
        start_time_ms INTEGER NOT NULL DEFAULT 0,
        sort_order INTEGER NOT NULL DEFAULT 0,
        metadata TEXT,
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_video_clips_session
    ON video_clips(session_id, sort_order)
    """,
)


class FlowDataNotFoundError(Exception):
    """Raised when planner data for a run cannot be located."""


def _dump_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _load_json(payload: str | None) -> Any:
    if not payload:
        return None
    return json.loads(payload)


def _ensure_schema_sync(
    conn: sqlite3.Connection,
    *,
    include_script_events: bool = False,
    include_video_clips: bool = True,
) -> None:
    conn.execute("PRAGMA journal_mode=WAL;")
    for statement in BASE_SCHEMA_SQL:
        conn.execute(statement)
    if include_script_events:
        for statement in SCRIPT_EVENTS_SCHEMA_SQL:
            conn.execute(statement)
    if include_video_clips:
        for statement in VIDEO_CLIPS_SCHEMA_SQL:
            conn.execute(statement)
