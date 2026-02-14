"""
Asynchronous chat server for coordinating agent runs.

Key responsibilities:
- Accept chat requests and launch agent runs in the background.
- Persist run events to disk so they survive HTTP disconnects.
- Expose polling endpoints for the frontend to retrieve run progress.
"""

from datetime import datetime
from pathlib import Path

import httpx
from agno.db.base import SessionType
from agno.os import AgentOS
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from agent.agent import new_agent, session_db
from routes.audio import router as audio_router
from routes.files import router as files_router
from routes.image import router as image_router
from routes.skills import router as skills_router
from routes.video import router as video_router
from routes.video_clips import router as video_clips_router

# -----------------------------------------------------------------------------
# AgentOS setup
# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
# External dependencies required for endpoints
# -----------------------------------------------------------------------------
from runtime.run_manager import (  # noqa: E402
    RunManager,
)

# -----------------------------------------------------------------------------
# Run management
# -----------------------------------------------------------------------------
RUN_STORAGE_DIR = Path(__file__).parent / "runtime" / "runs"
RUN_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
run_manager = RunManager(storage_dir=RUN_STORAGE_DIR)


# -----------------------------------------------------------------------------
# Initialize trace once at application startup
# -----------------------------------------------------------------------------
from runtime import trace  # noqa: E402

trace.initialize_trace(app_id="ai.llm.peanut-agent")

# -----------------------------------------------------------------------------
# AgentOS setup
# -----------------------------------------------------------------------------

agent_os = AgentOS(agents=[new_agent()])
app = agent_os.get_app()
app.title = "Huasheng Agent Chat Server"
# -----------------------------------------------------------------------------
# FastAPI application setup
# -----------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件目录
output_dir = Path(__file__).parent / "public" / "output"
output_dir.mkdir(parents=True, exist_ok=True)


# 自定义StaticFiles添加CORS头
class CORSStaticFiles(StaticFiles):
    async def __call__(self, scope, receive, send):
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"access-control-allow-origin", b"*"))
                headers.append((b"access-control-allow-methods", b"GET, OPTIONS"))
                headers.append((b"access-control-allow-headers", b"*"))
                message["headers"] = headers
            await send(message)

        await super().__call__(scope, receive, send_wrapper)


app.mount("/output", CORSStaticFiles(directory=str(output_dir)), name="output")


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@app.get("/api/sessions/{session_id}/messages")
async def get_session_messages(session_id: str, user_id: str = None):
    """获取会话消息历史"""
    try:
        session = session_db.get_session(
            session_id=session_id,
            session_type=SessionType.AGENT,
            user_id=user_id,
            deserialize=True,
        )

        if not session:
            raise HTTPException(
                status_code=404, detail=f"Session {session_id} not found"
            )

        messages = session.get_messages()

        formatted_messages = []
        for msg in messages:
            role = msg.role if hasattr(msg, "role") else "unknown"
            content = msg.content if hasattr(msg, "content") else ""
            created_at = msg.created_at if hasattr(msg, "created_at") else None

            if role == "system" or role == "tool":
                continue

            if isinstance(content, list):
                text_content = ""
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        text_content += item.get("text", "")
                content = text_content

            if not isinstance(content, str):
                content = str(content) if content else ""

            if not content or content.strip() == "":
                continue

            formatted_messages.append(
                {
                    "id": str(len(formatted_messages) + 1),
                    "role": "agent" if role == "assistant" else "user",
                    "content": content,
                    "timestamp": created_at,
                }
            )

        return {
            "session_id": session_id,
            "messages": formatted_messages,
            "total": len(formatted_messages),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to retrieve messages: {str(e)}"
        )


@app.get("/proxy/media")
async def proxy_media(url: str):
    """
    Proxy media files to avoid CORS/403 issues.
    Useful for external URLs that block direct browser access.

    Args:
        url: The URL of the media file to proxy

    Returns:
        Streamed media content with appropriate headers
    """
    from urllib.parse import unquote

    try:
        # Decode URL if it was encoded
        decoded_url = unquote(url)

        # Headers to mimic browser request (use ASCII-safe values)
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
        }

        async with httpx.AsyncClient(follow_redirects=True, timeout=60.0) as client:
            response = await client.get(decoded_url, headers=headers)

            if response.status_code != 200:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to fetch media: {response.status_code}",
                )

            # Get content type from response or guess from URL
            content_type = response.headers.get("content-type", "video/mp4")
            content_length = len(response.content)

            # Return streaming response with CORS headers
            return StreamingResponse(
                iter([response.content]),
                media_type=content_type,
                headers={
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Methods": "GET, OPTIONS",
                    "Access-Control-Allow-Headers": "*",
                    "Cache-Control": "public, max-age=3600",
                    "Content-Length": str(content_length),
                },
            )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504, detail="Request timeout while fetching media"
        )
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch media: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Proxy error: {str(e)}")


app.include_router(files_router)
app.include_router(skills_router)
app.include_router(video_clips_router)
app.include_router(image_router)
app.include_router(video_router)
app.include_router(audio_router)

# -----------------------------------------------------------------------------
# Frontend static files serving
# -----------------------------------------------------------------------------
DIST_DIR = Path(__file__).parent / "dist"

# Mount static assets (CSS, JS, images, etc.)
if DIST_DIR.exists():
    static_dir = DIST_DIR / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Remove AgentOS default root route to serve frontend instead
app.routes[:] = [
    route for route in app.routes if not (hasattr(route, "path") and route.path == "/")
]


@app.get("/")
async def serve_index():
    """Serve the frontend index.html"""
    index_file = DIST_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file, media_type="text/html")
    return {
        "service": "Huasheng Agent Chat Server",
        "version": "2.0.0",
        "endpoints": {
            "health": "/api/health",
        },
    }


@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    """
    Catch-all route for SPA routing.
    Serves static files if they exist, otherwise returns index.html for client-side routing.
    """
    # Skip API routes
    if full_path.startswith(("api/", "agents/", "sessions/", "output/", "proxy/")):
        raise HTTPException(status_code=404, detail="Not found")

    # Try to serve the file directly if it exists
    file_path = DIST_DIR / full_path
    if file_path.exists() and file_path.is_file():
        return FileResponse(file_path)

    # For SPA routing, return index.html
    index_file = DIST_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file, media_type="text/html")

    raise HTTPException(status_code=404, detail="Not found")


if __name__ == "__main__":
    agent_os.serve(
        app="main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        access_log=True,
    )
