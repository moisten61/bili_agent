"""LLM文件写入工具 - 使用独立LLM流式生成任意文件内容"""

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path

from agno.agent import Agent
from agno.run import RunContext
from agno.tools import tool

from helper.model_selector import get_model

logger = logging.getLogger(__name__)

# 文件存储目录
FILES_OUTPUT_DIR = Path(__file__).parent.parent.parent / "public" / "output" / "docs"
FILES_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 全局文件状态存储 (session_id -> file_state)
_file_states: dict = {}

# SSE事件队列 (session_id -> asyncio.Queue)
_event_queues: dict = {}


def get_event_queue(session_id: str) -> asyncio.Queue:
    """获取或创建会话的事件队列"""
    if session_id not in _event_queues:
        _event_queues[session_id] = asyncio.Queue()
    return _event_queues[session_id]


def remove_event_queue(session_id: str):
    """移除会话的事件队列"""
    if session_id in _event_queues:
        del _event_queues[session_id]


async def emit_file_event(session_id: str, event_type: str, data: dict):
    """向前端发送文件事件"""
    logger.info(
        f"emit_file_event: session_id={session_id}, type={event_type}, queues={list(_event_queues.keys())}"
    )

    if not session_id:
        logger.warning("emit_file_event: session_id is empty, skipping")
        return

    # 如果队列不存在，创建一个（以防前端稍后连接）
    if session_id not in _event_queues:
        logger.info(f"Creating event queue for session: {session_id}")
        _event_queues[session_id] = asyncio.Queue()

    event = {"type": event_type, "data": data, "timestamp": datetime.now().isoformat()}
    await _event_queues[session_id].put(event)
    logger.info(f"Event pushed to queue: {event_type}")


def get_file_state(session_id: str) -> dict:
    """获取文件状态"""
    if session_id not in _file_states:
        _file_states[session_id] = {
            "content": "",
            "filename": "",
            "file_type": "",
            "is_writing": False,
            "file_path": None,
            "file_url": None,
            "created_at": None,
            "updated_at": None,
        }
    return _file_states[session_id]


def clear_file_state(session_id: str):
    """清除文件状态"""
    if session_id in _file_states:
        del _file_states[session_id]


def get_file_extension(file_type: str) -> str:
    """根据文件类型获取扩展名"""
    type_map = {
        "markdown": ".md",
        "md": ".md",
        "python": ".py",
        "javascript": ".js",
        "typescript": ".ts",
        "json": ".json",
        "yaml": ".yaml",
        "yml": ".yml",
        "html": ".html",
        "css": ".css",
        "text": ".txt",
        "txt": ".txt",
    }
    return type_map.get(file_type.lower(), ".md")


@tool
async def llm_write_file(
    prompt: str,
    filename: str = "output",
    file_type: str = "markdown",
    system_prompt: str = "",
    run_context: RunContext = None,
) -> str:
    """
    使用LLM流式生成文件内容并写入临时文件。

    该工具会调用独立的LLM来根据提示生成文件内容，内容会流式写入并实时显示在用户界面右侧。
    生成完成后，文件会保存到临时目录并返回文件链接。

    Args:
        prompt: 生成文件内容的提示词，描述需要生成什么样的内容
        filename: 文件名（不含扩展名），默认为"output"
        file_type: 文件类型，支持: markdown, python, javascript, typescript, json, yaml, html, css, text
        system_prompt: 可选的系统提示词，用于定制LLM的行为
        run_context: 运行上下文，由agno框架自动注入，包含session_id等信息

    Returns:
        JSON字符串，包含文件信息和下载链接

    使用示例:
        llm_write_file(
            prompt="生成一份关于奶酪的视频创作规划书，包含项目概述、创意方向、场景规划",
            filename="创作规划书",
            file_type="markdown",
            system_prompt="你是一个专业的视频创作规划专家"
        )
    """
    try:
        # 从run_context获取session_id
        session_id = run_context.session_id if run_context else ""
        logger.info(f"llm_write_file called with session_id: {session_id}")

        state = get_file_state(session_id)

        # 初始化状态
        state["content"] = ""
        state["filename"] = filename
        state["file_type"] = file_type
        state["is_writing"] = True
        state["created_at"] = datetime.now().isoformat()
        state["updated_at"] = datetime.now().isoformat()

        # 发送开始事件
        await emit_file_event(
            session_id, "file_start", {"filename": filename, "file_type": file_type}
        )

        logger.info(f"Starting LLM file generation: {filename}.{file_type}")

        # 构建消息
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        else:
            messages.append(
                {
                    "role": "system",
                    "content": "你是一个专业的内容生成助手。请根据用户的要求生成高质量的内容。直接输出内容，不要添加额外的解释。",
                }
            )
        messages.append({"role": "user", "content": prompt})

        # 调用LLM流式生成
        model = get_model("peanut")

        agent = Agent(model=model)
        async for e in agent.arun(input=messages, stream=True):
            if e.event == "RunContent":
                content_chunk = e.content
                state["content"] += content_chunk
                state["updated_at"] = datetime.now().isoformat()

                # 发送内容追加事件
                await emit_file_event(
                    session_id,
                    "file_chunk",
                    {"chunk": content_chunk, "full_content": state["content"]},
                )

        # 完成写入
        state["is_writing"] = False
        state["updated_at"] = datetime.now().isoformat()

        # 生成文件名并保存
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_filename = "".join(
            c for c in filename if c.isalnum() or c in " _-中文"
        ).strip()
        if not safe_filename:
            safe_filename = "output"
        ext = get_file_extension(file_type)
        full_filename = f"{safe_filename}_{timestamp}{ext}"
        file_path = FILES_OUTPUT_DIR / full_filename

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(state["content"])

        file_url = f"/output/docs/{full_filename}"
        state["file_path"] = str(file_path)
        state["file_url"] = file_url

        # 发送完成事件
        await emit_file_event(
            session_id,
            "file_finish",
            {
                "filename": full_filename,
                "file_type": file_type,
                "file_url": file_url,
                "content": state["content"],
                "content_length": len(state["content"]),
            },
        )

        logger.info(f"File saved: {file_path}")

        return json.dumps(
            {
                "success": True,
                "filename": full_filename,
                "file_type": file_type,
                "file_url": file_url,
                "content_length": len(state["content"]),
                "message": f"文件已生成并保存: {full_filename}",
            },
            ensure_ascii=False,
        )

    except Exception as e:
        logger.error(f"LLM file write failed: {e}")
        state = get_file_state(session_id)
        state["is_writing"] = False

        # 发送错误事件
        await emit_file_event(session_id, "file_error", {"error": str(e)})

        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


# 导出
__all__ = [
    "llm_write_file",
    "get_file_state",
    "clear_file_state",
    "get_event_queue",
    "remove_event_queue",
    "emit_file_event",
    "FILES_OUTPUT_DIR",
]
