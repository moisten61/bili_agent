"""视频分镜管理工具 - 为Agent提供管理视频分镜的能力"""

import json
import logging
from pathlib import Path
from typing import List, Literal, Optional

from agno.run import RunContext
from agno.tools import tool

from storage.manager import SQLiteManager
from storage.tables.video_clips import VideoClip, VideoClipsTable

logger = logging.getLogger(__name__)

# 数据库路径
DB_PATH = Path(__file__).parent.parent.parent / "samples" / "planner.db"
db_manager = SQLiteManager(DB_PATH)
video_clips_table = VideoClipsTable(db_manager)


@tool
async def manage_video_clips(
    action: Literal["create", "update", "delete", "get", "replace"],
    clips: Optional[List[dict]] = None,
    clip_id: Optional[int] = None,
    run_context: RunContext = None,
) -> str:
    """管理视频分镜数据的通用工具。支持创建、更新、删除、查询和替换视频分镜。

    该工具允许Agent操作存储在数据库中的视频分镜数据，包括分镜编号、时长、文本内容等信息。

    Args:
        action(str): 操作类型
            - "create": 创建单个视频分镜（需要提供clips列表，只使用第一个元素）
            - "update": 更新指定的视频分镜（需要提供clip_id和clips列表）
            - "delete": 删除指定的视频分镜（需要提供clip_id）
            - "get": 获取会话的所有视频分镜
            - "replace": 替换会话的所有视频分镜（先删除后创建，需要提供clips列表）
        clips(Optional[List[dict]]): 视频分镜数据列表，每个元素包含：
            - clip_number: 分镜编号（如："镜01", "镜02"）
            - duration_ms: 分镜时长（毫秒）
            - text: 分镜文本内容
            - thumbnail_url: 缩略图URL（可选）
            - start_time_ms: 起始时间（毫秒，可选，默认0）
            - sort_order: 排序顺序（可选，默认0）
        clip_id(Optional[int]): 视频分镜ID，用于update和delete操作

    Returns:
        JSON字符串，包含操作结果和数据

    使用示例:
        # 批量创建视频分镜
        manage_video_clips(
            action="replace",
            clips=[
                {
                    "clip_number": "镜01",
                    "duration_ms": 6000,
                    "text": "亲人们！",
                    "start_time_ms": 0,
                    "sort_order": 0
                },
                {
                    "clip_number": "镜02",
                    "duration_ms": 8320,
                    "text": "谁还没被朋友教唆买过奶酪呢？",
                    "start_time_ms": 6000,
                    "sort_order": 1
                }
            ]
        )

        # 更新单个分镜
        manage_video_clips(
            action="update",
            clip_id=1,
            clips=[{"text": "新的文本内容"}]
        )

        # 获取所有分镜
        manage_video_clips(
            action="get"
        )

        # 删除分镜
        manage_video_clips(
            action="delete",
            clip_id=1
        )
    """
    try:
        # 从 run_context 获取 session_id
        if not run_context or not run_context.session_id:
            return json.dumps(
                {"success": False, "error": "session_id is required from run_context"},
                ensure_ascii=False,
            )

        session_id = run_context.session_id

        logger.info(f"🎬 manage_video_clips: action={action}, session_id={session_id}")

        async with db_manager.connection() as conn:
            if action == "get":
                # 获取会话的所有视频分镜
                clips_data = await video_clips_table.fetch_clips_by_session(
                    conn, session_id
                )
                result = [clip.model_dump() for clip in clips_data]

                logger.info(f"✅ Fetched {len(result)} video clips")

                return json.dumps(
                    {
                        "success": True,
                        "clips": result,
                        "count": len(result),
                        "message": f"Fetched {len(result)} clips successfully",
                    },
                    ensure_ascii=False,
                )

            elif action == "create":
                # 创建单个视频分镜
                if not clips or len(clips) == 0:
                    return json.dumps(
                        {
                            "success": False,
                            "error": "clips data is required for create action",
                        },
                        ensure_ascii=False,
                    )

                clip_data = clips[0]
                clip = VideoClip(session_id=session_id, **clip_data)
                clip_id = await video_clips_table.create_clip(conn, clip)
                await conn.commit()

                created_clip = await video_clips_table.fetch_clip_by_id(conn, clip_id)

                logger.info(f"✅ Created video clip with ID: {clip_id}")

                return json.dumps(
                    {
                        "success": True,
                        "clip": created_clip.model_dump() if created_clip else None,
                        "message": "Clip created successfully",
                    },
                    ensure_ascii=False,
                )

            elif action == "update":
                # 更新视频分镜
                if not clip_id:
                    return json.dumps(
                        {
                            "success": False,
                            "error": "clip_id is required for update action",
                        },
                        ensure_ascii=False,
                    )

                if not clips or len(clips) == 0:
                    return json.dumps(
                        {
                            "success": False,
                            "error": "clips data is required for update action",
                        },
                        ensure_ascii=False,
                    )

                existing_clip = await video_clips_table.fetch_clip_by_id(conn, clip_id)
                if not existing_clip:
                    return json.dumps(
                        {"success": False, "error": "Clip not found"},
                        ensure_ascii=False,
                    )

                # 合并更新数据
                update_data = clips[0]
                updated_clip = existing_clip.model_copy(update=update_data)

                await video_clips_table.update_clip(conn, clip_id, updated_clip)
                await conn.commit()

                result_clip = await video_clips_table.fetch_clip_by_id(conn, clip_id)

                logger.info(f"✅ Updated video clip: {clip_id}")

                return json.dumps(
                    {
                        "success": True,
                        "clip": result_clip.model_dump() if result_clip else None,
                        "message": "Clip updated successfully",
                    },
                    ensure_ascii=False,
                )

            elif action == "delete":
                # 删除视频分镜
                if not clip_id:
                    return json.dumps(
                        {
                            "success": False,
                            "error": "clip_id is required for delete action",
                        },
                        ensure_ascii=False,
                    )

                existing_clip = await video_clips_table.fetch_clip_by_id(conn, clip_id)
                if not existing_clip:
                    return json.dumps(
                        {"success": False, "error": "Clip not found"},
                        ensure_ascii=False,
                    )

                await video_clips_table.delete_clip(conn, clip_id)
                await conn.commit()

                logger.info(f"✅ Deleted video clip: {clip_id}")

                return json.dumps(
                    {"success": True, "message": "Clip deleted successfully"},
                    ensure_ascii=False,
                )

            elif action == "replace":
                # 替换会话的所有视频分镜
                if not clips:
                    return json.dumps(
                        {
                            "success": False,
                            "error": "clips data is required for replace action",
                        },
                        ensure_ascii=False,
                    )

                clip_objects = [
                    VideoClip(session_id=session_id, **clip_data) for clip_data in clips
                ]

                await video_clips_table.replace_clips(conn, session_id, clip_objects)
                await conn.commit()

                result_clips = await video_clips_table.fetch_clips_by_session(
                    conn, session_id
                )

                logger.info(
                    f"✅ Replaced video clips for session: {session_id} with {len(result_clips)} clips"
                )

                return json.dumps(
                    {
                        "success": True,
                        "clips": [clip.model_dump() for clip in result_clips],
                        "count": len(result_clips),
                        "message": f"Replaced with {len(result_clips)} clips successfully",
                    },
                    ensure_ascii=False,
                )

            else:
                return json.dumps(
                    {
                        "success": False,
                        "error": f"Unknown action: {action}. Supported actions: create, update, delete, get, replace",
                    },
                    ensure_ascii=False,
                )

    except Exception as e:
        logger.error(f"❌ manage_video_clips failed: {e}", exc_info=True)
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


# 导出
__all__ = ["manage_video_clips"]
