"""
File management and streaming API routes
"""

import asyncio
import json
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from agent.tools.document import (
    FILES_OUTPUT_DIR,
    clear_file_state,
    get_event_queue,
    get_file_state,
    remove_event_queue,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["files"])


# ==================== API Routes ====================


@router.get("/files/{session_id}")
async def get_file(session_id: str):
    """获取当前会话的文件内容"""
    try:
        state = get_file_state(session_id)
        return {
            "success": True,
            "filename": state["filename"],
            "file_type": state["file_type"],
            "content": state["content"],
            "is_writing": state["is_writing"],
            "file_url": state["file_url"],
            "created_at": state["created_at"],
            "updated_at": state["updated_at"],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/files/{session_id}/stream")
async def stream_file(session_id: str):
    """流式获取文件更新事件（SSE）"""

    async def event_generator():
        queue = get_event_queue(session_id)

        # 首先发送当前文件状态
        state = get_file_state(session_id)
        if state["content"]:
            yield f"data: {json.dumps({'type': 'file_state', 'data': state}, ensure_ascii=False)}\n\n"

        try:
            while True:
                try:
                    # 等待新事件，超时5秒发送心跳
                    event = await asyncio.wait_for(queue.get(), timeout=5.0)
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    # 发送心跳保持连接
                    yield f"data: {json.dumps({'type': 'heartbeat'}, ensure_ascii=False)}\n\n"
        except asyncio.CancelledError:
            remove_event_queue(session_id)
            raise

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.delete("/files/{session_id}")
async def clear_file(session_id: str):
    """清除会话的文件状态"""
    try:
        clear_file_state(session_id)
        return {"success": True, "message": "File cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/files/{session_id}/download")
async def download_file(session_id: str):
    """下载文件"""
    try:
        state = get_file_state(session_id)
        if not state["content"]:
            raise HTTPException(status_code=404, detail="File not found")

        content = state["content"]
        filename = state["filename"] or "output"
        file_type = state["file_type"] or "txt"

        # 设置正确的MIME类型
        mime_types = {
            "markdown": "text/markdown",
            "md": "text/markdown",
            "python": "text/x-python",
            "javascript": "application/javascript",
            "typescript": "application/typescript",
            "json": "application/json",
            "yaml": "application/x-yaml",
            "html": "text/html",
            "css": "text/css",
            "text": "text/plain",
            "txt": "text/plain",
        }
        mime_type = mime_types.get(file_type.lower(), "text/plain")

        return StreamingResponse(
            iter([content.encode("utf-8")]),
            media_type=mime_type,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}.{file_type}"',
                "Access-Control-Allow-Origin": "*",
            },
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/file/{filename:path}")
async def serve_file(filename: str):
    """代理 /file/ 请求到生成的文件目录"""
    import urllib.parse

    # URL 解码文件名
    decoded_filename = urllib.parse.unquote(filename)
    file_path = FILES_OUTPUT_DIR / decoded_filename

    if not file_path.exists():
        raise HTTPException(
            status_code=404, detail=f"File not found: {decoded_filename}"
        )

    # 根据扩展名设置 MIME 类型
    ext = file_path.suffix.lower()
    mime_types = {
        ".md": "text/markdown; charset=utf-8",
        ".txt": "text/plain; charset=utf-8",
        ".py": "text/x-python; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".ts": "application/typescript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".html": "text/html; charset=utf-8",
        ".css": "text/css; charset=utf-8",
    }
    media_type = mime_types.get(ext, "text/plain; charset=utf-8")

    return FileResponse(
        path=file_path,
        media_type=media_type,
        headers={
            "Access-Control-Allow-Origin": "*",
            "Cache-Control": "public, max-age=3600",
        },
    )
