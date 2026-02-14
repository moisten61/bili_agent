import asyncio
import time

import httpx
from pydantic import BaseModel
from tenacity import retry, stop_after_attempt, wait_random

from .limiter import async_rate_limiter


class AudioConfig(BaseModel):
    url: str
    duration_ms: int


class VideoMergeClient:
    def __init__(self, base_url: str = "http://pre-pptvideo.bilibili.co"):
        self.base_url = base_url

    @async_rate_limiter(max_qps=2, max_concurrent=3)  # 可根据需要调整参数
    @retry(stop=stop_after_attempt(3), wait=wait_random(min=2, max=10), reraise=True)
    async def merge(
        self,
        videos: list[str],
        audios: list[AudioConfig],
        srt_texts: list[str] | None = None,
        timeout: int = 120,
        interval: int = 2,
    ) -> str:
        """
        提交视频合并任务并等待完成
        :param videos: 视频URL列表
        :param audios: 音频配置列表
        :param srt_texts: SRT字幕文本列表
        :param timeout: 超时时间(秒)
        :param interval: 轮询间隔(秒)
        :return: 成功时的视频URL
        """
        task_id = await self._merge_async(videos, audios, srt_texts)
        return await self._poll_status(task_id, timeout, interval)

    async def _merge_async(
        self,
        videos: list[str],
        audios: list[AudioConfig],
        srt_texts: list[str] | None = None,
    ) -> str:
        """
        提交视频合并任务
        :param videos: 视频URL列表
        :param audios: 音频配置列表 [{'url': '...', 'duration_ms': 1000}]
        :param srt_texts: SRT字幕文本列表
        :return: task_id
        """
        url = f"{self.base_url}/api/render/video/merge_async"
        payload = {
            "videos": videos,
            "audios": [a.model_dump() for a in audios],
            "srtTexts": srt_texts,
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=payload, timeout=10)
                response.raise_for_status()
                return response.json().get("task_id")
        except httpx.HTTPError as e:
            raise Exception(f"提交视频合并任务失败: {str(e)}")

    async def _get_status(self, task_id: str) -> dict:
        """
        查询任务状态
        :param task_id: 任务ID
        :return: 任务状态信息
        """
        url = f"{self.base_url}/api/render/video/status/{task_id}"
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=10)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise Exception(f"查询任务状态失败: {str(e)}")

    async def _poll_status(self, task_id: str, timeout: int, interval: int) -> str:
        """
        轮询任务状态直到完成或超时
        :param task_id: 任务ID
        :param timeout: 超时时间(秒)
        :param interval: 轮询间隔(秒)
        :return: 成功时的任务信息
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                status_info = await self._get_status(task_id)
                status = status_info.get("status")

                if status == "success":
                    result_video_url = status_info.get("outputUrl", "")
                    if not result_video_url:
                        raise Exception("视频合并成功，但未返回输出URL")
                    return result_video_url

                if status == "failed":
                    error_msg = status_info.get("error", "未知错误")
                    raise Exception(f"视频合并失败: {error_msg}")

                if status == "unknown":
                    raise Exception("任务不存在或已过期")

            except Exception as e:
                print(f"轮询任务状态时出错: {str(e)}")
                raise Exception(f"轮询任务状态失败: {str(e)}")

            await asyncio.sleep(interval)

        raise TimeoutError(f"视频合并任务超时 ({timeout}秒)")
