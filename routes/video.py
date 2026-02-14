"""
Video material search API routes
"""

import logging
from typing import List, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from services.material_search import (
    SentenceItem as MaterialSentenceItem,
)
from services.material_search import (
    SentenceMaterialInput,
    search_material,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["video"])


# ==================== Models ====================


class SentenceItem(BaseModel):
    """Single sentence item for video material search"""

    text: str = Field(..., description="Scene description text")
    audio_duration_ms: int = Field(..., description="Duration of audio in milliseconds")


class SearchVideoMaterialRequest(BaseModel):
    """Request model for video material search"""

    sentences: List[SentenceItem] = Field(
        ..., description="List of sentences with descriptions and durations"
    )


class SearchVideoMaterialResponse(BaseModel):
    """Response model for video material search"""

    success: bool
    video_urls: Optional[List[str]] = None
    count: Optional[int] = None
    message: Optional[str] = None
    error: Optional[str] = None


# ==================== API Routes ====================


@router.post("/search_video_material", response_model=SearchVideoMaterialResponse)
async def search_video_material(
    request: SearchVideoMaterialRequest,
) -> SearchVideoMaterialResponse:
    """
    Search for video materials based on scene descriptions.

    This endpoint searches for appropriate video materials matching the
    provided scene descriptions and durations.

    Args:
        request: Search request containing list of sentences with descriptions

    Returns:
        SearchVideoMaterialResponse with list of video URLs

    Raises:
        HTTPException: If search fails
    """
    try:
        logger.info(f"🔍 Searching video materials for {len(request.sentences)} scenes")

        # 转换请求格式
        material_sentences = [
            MaterialSentenceItem(
                text=sentence.text, audio_duration_ms=sentence.audio_duration_ms
            )
            for sentence in request.sentences
        ]
        material_input = SentenceMaterialInput(sentences=material_sentences)

        # 调用素材搜索服务
        video_urls = await search_material(material_input)

        logger.info(f"✅ Found {len(video_urls)} video materials")

        return SearchVideoMaterialResponse(
            success=True,
            video_urls=video_urls,
            count=len(video_urls),
            message=f"Video material search completed. Found {len(video_urls)} materials.",
        )

    except Exception as e:
        error_msg = f"Video material search failed: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return SearchVideoMaterialResponse(success=False, error=error_msg)
