from typing import Any, List, Optional, Dict
import time

import aiosqlite
from pydantic import BaseModel, Field

from ..base import _dump_json, _load_json
from ..manager import SQLiteManager


class VideoClip(BaseModel):
    """Video clip model"""

    clip_id: Optional[int] = None
    session_id: str
    clip_number: str = Field(..., description="分镜编号，如：镜01, 镜02")
    duration_ms: int = Field(..., description="分镜时长（毫秒）")
    text: str = Field(..., description="分镜文本内容")
    thumbnail_url: Optional[str] = Field(None, description="缩略图URL")
    start_time_ms: int = Field(0, description="起始时间（毫秒）")
    sort_order: int = Field(0, description="排序顺序")
    metadata: Optional[Dict[str, Any]] = Field(None, description="额外元数据")
    created_at: Optional[int] = None
    updated_at: Optional[int] = None


class VideoClipsTable:
    """Video clips persistence primitives."""

    def __init__(self, manager: SQLiteManager):
        self._manager = manager

    @staticmethod
    def _serialize_clip(clip: VideoClip) -> Dict[str, Any]:
        """序列化 VideoClip 为数据库字段"""
        now = int(time.time())
        return {
            "session_id": clip.session_id,
            "clip_number": clip.clip_number,
            "duration_ms": clip.duration_ms,
            "text": clip.text,
            "thumbnail_url": clip.thumbnail_url,
            "start_time_ms": clip.start_time_ms,
            "sort_order": clip.sort_order,
            "metadata": _dump_json(clip.metadata) if clip.metadata else None,
            "created_at": clip.created_at or now,
            "updated_at": now,
        }

    @staticmethod
    def _hydrate_clip(row: Dict[str, Any]) -> VideoClip:
        """从数据库行创建 VideoClip"""
        return VideoClip(
            clip_id=row["clip_id"],
            session_id=row["session_id"],
            clip_number=row["clip_number"],
            duration_ms=row["duration_ms"],
            text=row["text"],
            thumbnail_url=row["thumbnail_url"],
            start_time_ms=row["start_time_ms"],
            sort_order=row["sort_order"],
            metadata=_load_json(row["metadata"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    async def create_clip(
        self, conn: aiosqlite.Connection, clip: VideoClip
    ) -> int:
        """创建新的视频分镜"""
        data = self._serialize_clip(clip)
        cursor = await conn.execute(
            """
            INSERT INTO video_clips
            (session_id, clip_number, duration_ms, text, thumbnail_url,
             start_time_ms, sort_order, metadata, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["session_id"],
                data["clip_number"],
                data["duration_ms"],
                data["text"],
                data["thumbnail_url"],
                data["start_time_ms"],
                data["sort_order"],
                data["metadata"],
                data["created_at"],
                data["updated_at"],
            ),
        )
        return cursor.lastrowid or 0

    async def update_clip(
        self, conn: aiosqlite.Connection, clip_id: int, clip: VideoClip
    ) -> None:
        """更新视频分镜"""
        data = self._serialize_clip(clip)
        await conn.execute(
            """
            UPDATE video_clips
            SET clip_number = ?, duration_ms = ?, text = ?,
                thumbnail_url = ?, start_time_ms = ?, sort_order = ?,
                metadata = ?, updated_at = ?
            WHERE clip_id = ?
            """,
            (
                data["clip_number"],
                data["duration_ms"],
                data["text"],
                data["thumbnail_url"],
                data["start_time_ms"],
                data["sort_order"],
                data["metadata"],
                data["updated_at"],
                clip_id,
            ),
        )

    async def delete_clip(
        self, conn: aiosqlite.Connection, clip_id: int
    ) -> None:
        """删除视频分镜"""
        await conn.execute(
            """
            DELETE FROM video_clips WHERE clip_id = ?
            """,
            (clip_id,),
        )

    async def delete_clips_by_session(
        self, conn: aiosqlite.Connection, session_id: str
    ) -> None:
        """删除会话的所有视频分镜"""
        await conn.execute(
            """
            DELETE FROM video_clips WHERE session_id = ?
            """,
            (session_id,),
        )

    async def fetch_clips_by_session(
        self, conn: aiosqlite.Connection, session_id: str
    ) -> List[VideoClip]:
        """获取会话的所有视频分镜"""
        cursor = await conn.execute(
            """
            SELECT * FROM video_clips
            WHERE session_id = ?
            ORDER BY sort_order ASC, clip_id ASC
            """,
            (session_id,),
        )
        rows = await cursor.fetchall()
        return [self._hydrate_clip(dict(row)) for row in rows]

    async def fetch_clip_by_id(
        self, conn: aiosqlite.Connection, clip_id: int
    ) -> Optional[VideoClip]:
        """根据ID获取视频分镜"""
        cursor = await conn.execute(
            """
            SELECT * FROM video_clips WHERE clip_id = ?
            """,
            (clip_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return self._hydrate_clip(dict(row))

    async def batch_create_clips(
        self, conn: aiosqlite.Connection, clips: List[VideoClip]
    ) -> List[int]:
        """批量创建视频分镜"""
        clip_ids = []
        for clip in clips:
            clip_id = await self.create_clip(conn, clip)
            clip_ids.append(clip_id)
        return clip_ids

    async def replace_clips(
        self, conn: aiosqlite.Connection, session_id: str, clips: List[VideoClip]
    ) -> None:
        """替换会话的所有视频分镜"""
        # 删除旧数据
        await self.delete_clips_by_session(conn, session_id)
        # 插入新数据
        await self.batch_create_clips(conn, clips)
