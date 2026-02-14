"""
Video clips API routes
"""

import logging
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from storage.manager import SQLiteManager
from storage.tables.video_clips import VideoClip, VideoClipsTable

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/video_clips", tags=["video_clips"])

# 数据库路径
DB_PATH = Path(__file__).parent.parent / "samples" / "planner.db"
db_manager = SQLiteManager(DB_PATH)
video_clips_table = VideoClipsTable(db_manager)


# ==================== Request/Response Models ====================


class VideoClipCreate(BaseModel):
    """创建视频分镜请求"""

    session_id: str
    clip_number: str = Field(..., description="分镜编号，如：镜01, 镜02")
    duration_ms: int = Field(..., description="分镜时长（毫秒）")
    text: str = Field(..., description="分镜文本内容")
    thumbnail_url: Optional[str] = Field(None, description="缩略图URL")
    start_time_ms: int = Field(0, description="起始时间（毫秒）")
    sort_order: int = Field(0, description="排序顺序")


class VideoClipUpdate(BaseModel):
    """更新视频分镜请求"""

    clip_number: Optional[str] = Field(None, description="分镜编号")
    duration_ms: Optional[int] = Field(None, description="分镜时长（毫秒）")
    text: Optional[str] = Field(None, description="分镜文本内容")
    thumbnail_url: Optional[str] = Field(None, description="缩略图URL")
    start_time_ms: Optional[int] = Field(None, description="起始时间（毫秒）")
    sort_order: Optional[int] = Field(None, description="排序顺序")


class BatchClipsRequest(BaseModel):
    """批量创建视频分镜请求"""

    session_id: str
    clips: List[VideoClipCreate]


class VideoClipResponse(BaseModel):
    """视频分镜响应"""

    success: bool
    clip: Optional[VideoClip] = None
    clips: Optional[List[VideoClip]] = None
    message: Optional[str] = None
    error: Optional[str] = None


# ==================== API Routes ====================


@router.get("/{session_id}", response_model=VideoClipResponse)
async def get_clips_by_session(session_id: str) -> VideoClipResponse:
    """
    获取会话的所有视频分镜

    Args:
        session_id: 会话ID

    Returns:
        包含视频分镜列表的响应
    """
    try:
        logger.info(f"🎬 Fetching video clips for session: {session_id}")

        async with db_manager.connection() as conn:
            clips = await video_clips_table.fetch_clips_by_session(conn, session_id)

        logger.info(f"✅ Found {len(clips)} video clips")

        return VideoClipResponse(
            success=True, clips=clips, message=f"Found {len(clips)} clips"
        )

    except Exception as e:
        error_msg = f"Failed to fetch video clips: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return VideoClipResponse(success=False, error=error_msg)


@router.post("/", response_model=VideoClipResponse)
async def create_clip(clip_data: VideoClipCreate) -> VideoClipResponse:
    """
    创建单个视频分镜

    Args:
        clip_data: 视频分镜数据

    Returns:
        创建成功的响应
    """
    try:
        logger.info(f"🎬 Creating video clip: {clip_data.clip_number}")

        clip = VideoClip(**clip_data.model_dump())

        async with db_manager.connection() as conn:
            clip_id = await video_clips_table.create_clip(conn, clip)
            await conn.commit()
            created_clip = await video_clips_table.fetch_clip_by_id(conn, clip_id)

        logger.info(f"✅ Video clip created with ID: {clip_id}")

        return VideoClipResponse(
            success=True,
            clip=created_clip,
            message="Clip created successfully",
        )

    except Exception as e:
        error_msg = f"Failed to create video clip: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return VideoClipResponse(success=False, error=error_msg)


@router.post("/batch", response_model=VideoClipResponse)
async def batch_create_clips(request: BatchClipsRequest) -> VideoClipResponse:
    """
    批量创建视频分镜

    Args:
        request: 批量创建请求

    Returns:
        批量创建成功的响应
    """
    try:
        logger.info(
            f"🎬 Batch creating {len(request.clips)} video clips for session: {request.session_id}"
        )

        clips = [VideoClip(**clip.model_dump()) for clip in request.clips]

        async with db_manager.connection() as conn:
            clip_ids = await video_clips_table.batch_create_clips(conn, clips)
            await conn.commit()
            created_clips = await video_clips_table.fetch_clips_by_session(
                conn, request.session_id
            )

        logger.info(f"✅ Created {len(clip_ids)} video clips")

        return VideoClipResponse(
            success=True,
            clips=created_clips,
            message=f"Batch created {len(clip_ids)} clips successfully",
        )

    except Exception as e:
        error_msg = f"Failed to batch create video clips: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return VideoClipResponse(success=False, error=error_msg)


@router.put("/{clip_id}", response_model=VideoClipResponse)
async def update_clip(clip_id: int, update_data: VideoClipUpdate) -> VideoClipResponse:
    """
    更新视频分镜

    Args:
        clip_id: 分镜ID
        update_data: 更新数据

    Returns:
        更新成功的响应
    """
    try:
        logger.info(f"🎬 Updating video clip: {clip_id}")

        async with db_manager.connection() as conn:
            existing_clip = await video_clips_table.fetch_clip_by_id(conn, clip_id)
            if not existing_clip:
                raise HTTPException(status_code=404, detail="Clip not found")

            # 合并更新数据
            update_dict = update_data.model_dump(exclude_none=True)
            updated_clip = existing_clip.model_copy(update=update_dict)

            await video_clips_table.update_clip(conn, clip_id, updated_clip)
            await conn.commit()
            result_clip = await video_clips_table.fetch_clip_by_id(conn, clip_id)

        logger.info(f"✅ Video clip updated: {clip_id}")

        return VideoClipResponse(
            success=True, clip=result_clip, message="Clip updated successfully"
        )

    except HTTPException:
        raise
    except Exception as e:
        error_msg = f"Failed to update video clip: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return VideoClipResponse(success=False, error=error_msg)


@router.delete("/{clip_id}", response_model=VideoClipResponse)
async def delete_clip(clip_id: int) -> VideoClipResponse:
    """
    删除视频分镜

    Args:
        clip_id: 分镜ID

    Returns:
        删除成功的响应
    """
    try:
        logger.info(f"🎬 Deleting video clip: {clip_id}")

        async with db_manager.connection() as conn:
            existing_clip = await video_clips_table.fetch_clip_by_id(conn, clip_id)
            if not existing_clip:
                raise HTTPException(status_code=404, detail="Clip not found")

            await video_clips_table.delete_clip(conn, clip_id)
            await conn.commit()

        logger.info(f"✅ Video clip deleted: {clip_id}")

        return VideoClipResponse(success=True, message="Clip deleted successfully")

    except HTTPException:
        raise
    except Exception as e:
        error_msg = f"Failed to delete video clip: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return VideoClipResponse(success=False, error=error_msg)


@router.delete("/session/{session_id}", response_model=VideoClipResponse)
async def delete_clips_by_session(session_id: str) -> VideoClipResponse:
    """
    删除会话的所有视频分镜

    Args:
        session_id: 会话ID

    Returns:
        删除成功的响应
    """
    try:
        logger.info(f"🎬 Deleting all video clips for session: {session_id}")

        async with db_manager.connection() as conn:
            await video_clips_table.delete_clips_by_session(conn, session_id)
            await conn.commit()

        logger.info(f"✅ All video clips deleted for session: {session_id}")

        return VideoClipResponse(success=True, message="All clips deleted successfully")

    except Exception as e:
        error_msg = f"Failed to delete video clips: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return VideoClipResponse(success=False, error=error_msg)


@router.post("/replace/{session_id}", response_model=VideoClipResponse)
async def replace_clips(
    session_id: str, request: BatchClipsRequest
) -> VideoClipResponse:
    """
    替换会话的所有视频分镜（先删除后创建）

    Args:
        session_id: 会话ID
        request: 批量创建请求

    Returns:
        替换成功的响应
    """
    try:
        logger.info(
            f"🎬 Replacing video clips for session: {session_id} with {len(request.clips)} new clips"
        )

        clips = [VideoClip(**clip.model_dump()) for clip in request.clips]

        async with db_manager.connection() as conn:
            await video_clips_table.replace_clips(conn, session_id, clips)
            await conn.commit()
            result_clips = await video_clips_table.fetch_clips_by_session(
                conn, session_id
            )

        logger.info(f"✅ Replaced video clips for session: {session_id}")

        return VideoClipResponse(
            success=True,
            clips=result_clips,
            message=f"Replaced with {len(result_clips)} clips successfully",
        )

    except Exception as e:
        error_msg = f"Failed to replace video clips: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return VideoClipResponse(success=False, error=error_msg)
