import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from .base import DEFAULT_PLANNER_DB_PATH, FlowDataNotFoundError, _ensure_schema_sync


def _fetch_session_id(conn: sqlite3.Connection, run_id: str) -> str:
    """
    Attempt to resolve the session_id for a run_id using several lookup strategies.
    """
    queries = [
        (
            "SELECT session_id FROM runs WHERE run_id = ? LIMIT 1",
            (run_id,),
        ),
        (
            "SELECT session_id FROM messages WHERE run_id = ? LIMIT 1",
            (run_id,),
        ),
        (
            "SELECT session_id FROM latest_runs WHERE run_id = ? LIMIT 1",
            (run_id,),
        ),
        (
            "SELECT session_id FROM scenes WHERE run_id = ? LIMIT 1",
            (run_id,),
        ),
        (
            "SELECT session_id FROM global_style WHERE run_id = ? LIMIT 1",
            (run_id,),
        ),
    ]

    for query, params in queries:
        row = conn.execute(query, params).fetchone()
        if row and row["session_id"]:
            return row["session_id"]
    raise FlowDataNotFoundError(f"Session not found for run_id={run_id}")


def load_flow_payload(
    run_id: str,
    db_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """
    Load planner data for the specified run_id and normalize it into the API shape.
    """
    target_path = Path(db_path) if db_path is not None else DEFAULT_PLANNER_DB_PATH
    if not target_path.exists():
        raise FlowDataNotFoundError(f"Planner database missing at {target_path}")

    conn = sqlite3.connect(target_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        _ensure_schema_sync(conn)
        conn.commit()
        session_id = _fetch_session_id(conn, run_id)

        scene_rows = conn.execute(
            """
            SELECT scene_number, data
            FROM scenes
            WHERE run_id = ? AND session_id = ?
            ORDER BY scene_number ASC
            """,
            (run_id, session_id),
        ).fetchall()

        scenes: List[Dict[str, Any]] = []
        full_script_segments: List[str] = []
        for row in scene_rows:
            payload = json.loads(row["data"])
            scene_number = payload.get("scene_number")
            script_text = payload.get("script", "") or ""
            video_url = payload.get("video_url", "") or ""
            audio_url = payload.get("audio_url", "") or ""
            duration_ms = payload.get("duration_ms", 0) or 0

            if script_text:
                full_script_segments.append(script_text)

            scene_entry: Dict[str, Any] = {
                "sceneNumber": scene_number,
                "script": script_text,
            }

            # Convert single audio to audioSegments format
            if audio_url:
                scene_entry["audioSegments"] = [
                    {
                        "url": audio_url,
                        "duration_ms": duration_ms,
                    }
                ]

            # Convert video_url to output format
            if video_url:
                scene_entry["output"] = {"url": video_url}

            scenes.append(scene_entry)

        global_style_row = conn.execute(
            """
            SELECT data
            FROM global_style
            WHERE run_id = ? AND session_id = ?
            """,
            (run_id, session_id),
        ).fetchone()
        global_style_text = (
            global_style_row["data"]
            if global_style_row and global_style_row["data"]
            else ""
        )
        global_style: Dict[str, Any] = {
            "visualStyle": global_style_text,
            "strategyMode": "",
        }

        response: Dict[str, Any] = {
            "script": "\n".join(full_script_segments),
            "preference": "",
            "globalStyle": global_style,
            "scenes": scenes,
        }

        return response
    finally:
        conn.close()
