"""
Image generation API routes using Nano Banana service.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.nano_banana import get_nano_banana_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/image", tags=["image"])


# ==================== Request/Response Models ====================


class GenerateImageRequest(BaseModel):
    """Request model for image generation."""

    prompt: str = Field(..., description="Text description of the image to generate")
    aspect_ratio: str = Field(
        default="9:16",
        description="Image aspect ratio (e.g., '9:16', '16:9', '1:1', '4:3', '3:4')",
    )
    image_urls: Optional[List[str]] = Field(
        default=None,
        description="List of reference image URLs for image-to-image generation",
    )
    images_base64: Optional[List[str]] = Field(
        default=None, description="List of reference images in base64 format"
    )
    system_prompt: Optional[str] = Field(
        default=None, description="Optional system prompt to guide image generation"
    )


class ImageOutput(BaseModel):
    """Single image output metadata."""

    filename: str = Field(..., description="Generated image filename")
    path: str = Field(..., description="Relative path to the image")
    url: str = Field(..., description="Full URL to access the image")
    size_mb: float = Field(..., description="File size in megabytes")
    mime_type: str = Field(..., description="Image MIME type")


class GenerateImageResponse(BaseModel):
    """Response model for image generation."""

    success: bool = Field(..., description="Whether the generation was successful")
    mode: str = Field(
        ..., description="Generation mode: 'text-to-image' or 'image-to-image'"
    )
    outputs: List[ImageOutput] = Field(
        ..., description="List of generated image outputs"
    )
    prompt: str = Field(..., description="The prompt used for generation")


class AnalyzeImageRequest(BaseModel):
    """Request model for image analysis."""

    image_url: str = Field(..., description="URL of the image to analyze")
    prompt: str = Field(
        default="Describe this image in detail.",
        description="Question or analysis request about the image",
    )


class AnalyzeImageResponse(BaseModel):
    """Response model for image analysis."""

    success: bool = Field(..., description="Whether the analysis was successful")
    result: str = Field(..., description="Analysis result text")


class ErrorResponse(BaseModel):
    """Error response model."""

    success: bool = Field(default=False)
    error: str = Field(..., description="Error message")


# ==================== API Endpoints ====================


@router.post(
    "/generate",
    response_model=GenerateImageResponse,
    responses={500: {"model": ErrorResponse}},
    summary="Generate image from text prompt",
    description="Generate an image using text prompt, optionally with reference images for image-to-image generation.",
)
async def generate_image(request: GenerateImageRequest):
    """
    Generate an image using the Nano Banana service.

    - **prompt**: Required text description of the image to generate
    - **aspect_ratio**: Image aspect ratio (default: "9:16")
    - **image_urls**: Optional list of reference image URLs
    - **images_base64**: Optional list of reference images in base64
    - **system_prompt**: Optional system prompt to guide generation
    """
    try:
        service = get_nano_banana_service(system_prompt=request.system_prompt)

        result = await service.generate_image(
            prompt=request.prompt,
            aspect_ratio=request.aspect_ratio,
            image_urls=request.image_urls,
            images_base64=request.images_base64,
        )

        return GenerateImageResponse(
            success=result["success"],
            mode=result["mode"],
            outputs=[ImageOutput(**output) for output in result["outputs"]],
            prompt=result["prompt"],
        )

    except Exception as e:
        logger.error(f"Image generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/analyze",
    response_model=AnalyzeImageResponse,
    responses={500: {"model": ErrorResponse}},
    summary="Analyze an image",
    description="Analyze an image and get a text description or answer questions about it.",
)
async def analyze_image(request: AnalyzeImageRequest):
    """
    Analyze an image using the Nano Banana vision API.

    - **image_url**: Required URL of the image to analyze
    - **prompt**: Question or analysis request (default: "Describe this image in detail.")
    """
    try:
        service = get_nano_banana_service()

        result = await service.analyze_image(
            image_url=request.image_url, prompt=request.prompt
        )

        # Check if result is an error message
        if result.startswith("Error"):
            raise HTTPException(status_code=500, detail=result)

        return AnalyzeImageResponse(success=True, result=result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Image analysis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
