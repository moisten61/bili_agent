"""
API routes for the chat server
"""

from .audio import router as audio_router
from .files import router as files_router
from .image import router as image_router
from .skills import router as skills_router
from .video import router as video_router
from .video_clips import router as video_clips_router

__all__ = [
    "audio_router",
    "video_router",
    "files_router",
    "skills_router",
    "video_clips_router",
    "image_router",
]
