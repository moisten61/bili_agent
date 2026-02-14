"""
Audio generation API routes for TTS (Text-to-Speech)
"""

import logging
import os
from typing import List, Optional

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["audio"])

# TTS API settings
TTS_BASE_URL = os.getenv("TTS_BASE_URL", "http://beats.bilibili.co/api/ttv_agent")
TTS_API_HEADER = os.getenv("TTS_API_HEADER", "agent-pick")

# Global HTTP client
_http_client = httpx.AsyncClient(
    timeout=120, limits=httpx.Limits(max_connections=500, max_keepalive_connections=200)
)


# ==================== Models ====================


class SRTEntry(BaseModel):
    """Single SRT subtitle entry"""

    start_time: float = Field(..., description="Start time in milliseconds")
    end_time: float = Field(..., description="End time in milliseconds")
    text: str = Field(..., description="Subtitle text")


class GenerateSpeechRequest(BaseModel):
    """Request model for speech generation"""

    text: str = Field(..., description="Text content to convert to speech")
    voice_id: str = Field(
        default="male-qn-jingying",
        description="Voice ID for TTS (e.g., male-qn-jingying, female-qn-yujie)",
    )
    voice_engine: str = Field(default="minimax", description="TTS engine to use")


class GenerateSpeechResponse(BaseModel):
    """Response model for speech generation"""

    success: bool
    audio_url: Optional[str] = None
    duration_ms: Optional[int] = None
    duration_seconds: Optional[float] = None
    srt_text: Optional[str] = None
    subtitle_entries: Optional[int] = None
    audio_meta: Optional[List[SRTEntry]] = None
    error: Optional[str] = None


# ==================== Helper Functions ====================


def format_srt_time(milliseconds: float) -> str:
    """Format milliseconds to SRT time format (HH:MM:SS,mmm)"""
    total_seconds = int(milliseconds / 1000)
    ms = int(milliseconds % 1000)
    seconds = total_seconds % 60
    total_minutes = total_seconds // 60
    minutes = total_minutes % 60
    hours = total_minutes // 60
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def srt_entries_to_srt_text(srt_entries: list[SRTEntry]) -> str:
    """Convert SRT entries to standard SRT format text"""
    srt_lines = []
    for index, entry in enumerate(srt_entries, start=1):
        start_time = format_srt_time(entry.start_time)
        end_time = format_srt_time(entry.end_time)
        srt_lines.append(f"{index}")
        srt_lines.append(f"{start_time} --> {end_time}")
        srt_lines.append(entry.text)
        srt_lines.append("")  # Empty line separator
    return "\n".join(srt_lines)


# ==================== API Routes ====================


@router.post("/generate_speech", response_model=GenerateSpeechResponse)
async def generate_speech(request: GenerateSpeechRequest) -> GenerateSpeechResponse:
    """
    Generate speech audio from text using TTS (Text-to-Speech).

    Args:
        request: Speech generation request containing text and voice settings

    Returns:
        GenerateSpeechResponse with audio URL, duration, and SRT subtitles

    Raises:
        HTTPException: If TTS API call fails
    """
    try:
        logger.info(
            f"🎤 Generating speech: {request.text[:50]}... (voice: {request.voice_id})"
        )

        # Call the TTS API
        url = f"{TTS_BASE_URL}/v1/get-audio"
        headers = {"x1-bilispy-color": TTS_API_HEADER}

        response = await _http_client.post(
            url,
            json={
                "text": request.text,
                "voice_id": request.voice_id,
                "voice_engine": request.voice_engine,
            },
            headers=headers,
        )

        response.raise_for_status()
        response_dict = response.json()

        code = response_dict.get("code", 0)
        message = response_dict.get("message", "")

        if code != 0:
            trace_id = response.headers.get("X-Bili-Trace-Id", "")
            error_msg = (
                f"TTS API call failed: {message} (code: {code}, trace_id: {trace_id})"
            )
            logger.error(f"❌ {error_msg}")
            raise HTTPException(status_code=500, detail=error_msg)

        # Parse result
        data = response_dict.get("data", {})
        audio_url = data.get("audio_url", "")
        duration_ms = data.get("duration_seconds", 0)  # Actually in milliseconds
        audio_meta_raw = data.get("audio_meta", [])

        # Convert audio_meta to SRTEntry objects with field mapping
        # TTS API may return different field names, handle both cases
        audio_meta = []
        current_start = 0
        for entry in audio_meta_raw:
            # Try to get start_time, fallback to calculating from previous end_time
            start_time = entry.get("start_time", entry.get("startTime", current_start))
            end_time = entry.get("end_time", entry.get("endTime", start_time))
            text = entry.get("text", entry.get("content", ""))

            audio_meta.append(
                SRTEntry(start_time=start_time, end_time=end_time, text=text)
            )
            current_start = end_time

        # Generate SRT text
        srt_text = srt_entries_to_srt_text(audio_meta)

        logger.info(
            f"✅ Speech generated: {len(audio_meta)} subtitles, {duration_ms}ms"
        )

        return GenerateSpeechResponse(
            success=True,
            audio_url=audio_url,
            duration_ms=duration_ms,
            duration_seconds=duration_ms / 1000.0,
            srt_text=srt_text,
            subtitle_entries=len(audio_meta),
            audio_meta=audio_meta,
        )

    except HTTPException:
        raise
    except Exception as e:
        error_msg = f"Speech generation failed: {str(e)}"
        logger.error(f"❌ {error_msg}")
        return GenerateSpeechResponse(success=False, error=error_msg)
