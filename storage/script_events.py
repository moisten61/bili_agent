import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .base import DEFAULT_PLANNER_DB_PATH, SCRIPT_EVENTS_SCHEMA_SQL, _ensure_schema_sync


def _ensure_script_events_schema(conn: sqlite3.Connection) -> None:
    for statement in SCRIPT_EVENTS_SCHEMA_SQL:
        conn.execute(statement)

    # Migrate existing tables to add is_finish column if it doesn't exist
    try:
        cursor = conn.execute("PRAGMA table_info(script_events)")
        columns = [row[1] for row in cursor.fetchall()]
        if "is_finish" not in columns:
            conn.execute(
                "ALTER TABLE script_events ADD COLUMN is_finish INTEGER NOT NULL DEFAULT 0"
            )
            conn.commit()
    except Exception:
        # Table might not exist yet, which is fine
        pass


def store_script_event(
    run_id: str,
    payload: Dict[str, Any],
    event_type: Optional[str] = None,
    is_finish: bool = False,
    db_path: Optional[str | Path] = None,
) -> int:
    """
    Persist a script event for the provided run_id and return the inserted event_id.
    """
    target_path = Path(db_path) if db_path is not None else DEFAULT_PLANNER_DB_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)

    record = json.dumps(payload, ensure_ascii=False, default=str)
    resolved_type = (
        event_type or (payload.get("type") if isinstance(payload, dict) else "") or ""
    )
    created_at = time.time()

    conn = sqlite3.connect(target_path, check_same_thread=False)
    try:
        _ensure_schema_sync(conn, include_script_events=True)
        _ensure_script_events_schema(conn)
        cursor = conn.execute(
            """
            INSERT INTO script_events (run_id, event_type, payload, created_at, is_finish)
            VALUES (?, ?, ?, ?, ?)
            """,
            (run_id, resolved_type, record, created_at, 1 if is_finish else 0),
        )
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        conn.close()


def fetch_script_events(
    run_id: str,
    after_event_id: Optional[int] = None,
    db_path: Optional[str | Path] = None,
    limit: Optional[int] = None,
    offset: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Retrieve stored script events for a run, optionally after a specific event_id.
    Supports batch reading with limit and offset to reduce database pressure.

    Args:
        run_id: The run identifier
        after_event_id: Only fetch events with event_id > after_event_id
        db_path: Optional database path
        limit: Maximum number of events to return (for batch reading)
        offset: Number of events to skip (for batch reading)
    """
    target_path = Path(db_path) if db_path is not None else DEFAULT_PLANNER_DB_PATH
    if not target_path.exists():
        return []

    conn = sqlite3.connect(target_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        _ensure_schema_sync(conn, include_script_events=True)
        _ensure_script_events_schema(conn)
        query = """
            SELECT event_id, run_id, event_type, payload, created_at, is_finish
            FROM script_events
            WHERE run_id = ?
        """
        params: List[Any] = [run_id]
        if after_event_id is not None:
            query += " AND event_id > ?"
            params.append(after_event_id)
        query += " ORDER BY event_id ASC"

        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
            if offset is not None:
                query += " OFFSET ?"
                params.append(offset)

        rows = conn.execute(query, params).fetchall()
        events: List[Dict[str, Any]] = []
        for row in rows:
            payload_raw = row["payload"]
            try:
                payload_obj = json.loads(payload_raw) if payload_raw else {}
            except json.JSONDecodeError:
                payload_obj = {"raw": payload_raw}

            try:
                is_finish = bool(row["is_finish"])
            except (KeyError, IndexError):
                is_finish = False

            events.append(
                {
                    "event_id": row["event_id"],
                    "run_id": row["run_id"],
                    "event_type": row["event_type"],
                    "payload": payload_obj,
                    "created_at": row["created_at"],
                    "is_finish": is_finish,
                }
            )
        return events
    finally:
        conn.close()
