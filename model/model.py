from enum import Enum

from pydantic import BaseModel, Field


class Audio(BaseModel):
    url: str
    duration_ms: int
    srt_text: str


class SceneState(str, Enum):
    PENDING = "PENDING"  # 待执行
    IN_PROGRESS = "IN_PROGRESS"  # 执行中
    COMPLETED = "COMPLETED"  # 已完成
    FAILED = "FAILED"  # 失败


class UpdateSceneInput(BaseModel):
    script: str = Field(..., description="The script for the scene.")
    video_url: str = Field(..., description="The URL of the video for the scene.")
    audio_url: str = Field(..., description="The URL of the audio for the scene.")
    duration_ms: int = Field(
        ..., description="The duration of the audio in milliseconds."
    )


class Scene(BaseModel):
    # state: SceneState = SceneState.PENDING
    # sentences: list[str] = []
    # audios: list[Audio] = []
    # video_urls: list[str] = []
    # merged_video_url: str = ""

    scene_number: int = Field(description="The scene number (1-based index).")
    script: str = Field(description="The script for the scene.")
    video_url: str = Field(description="The URL of the video for the scene.")
    audio_url: str = Field(description="The URL of the audio for the scene.")
    duration_ms: int = Field(description="The duration of the audio in milliseconds.")


class Plan(BaseModel):
    global_style: str
    scenes: list[Scene]
