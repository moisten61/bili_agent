import asyncio
import json

import httpx
from pydantic import BaseModel
from tenacity import retry, stop_after_attempt

from .limiter import async_rate_limiter


class SearchVideo(BaseModel):
    uri: str
    duration: float
    cover: str
    fps: float


class SRTEntry(BaseModel):
    start_time: float = 0  # ms
    end_time: float  # ms
    text: str


class Audio(BaseModel):
    audio_url: str
    duration_seconds: int  # NOTE: 实际是毫秒
    audio_meta: list[SRTEntry] = []

    def get_srt_text(self) -> str:
        return srt_entries_to_srt_text(self.audio_meta)


class GeneratedAudioSegment(BaseModel):
    sentence: str
    url: str
    duration_ms: int
    srt_text: str


class Caller:
    base_url: str

    def __init__(self):
        self.base_url = "http://beats.bilibili.co/api/ttv_agent/"

    @async_rate_limiter(max_qps=3, max_concurrent=10)
    async def split_texts(self, script: str) -> list[str]:
        response = await self._call(
            "POST",
            "/v1/split-text",
            json={"text": script},
        )
        return response.get("data", {}).get("scenes", [])

    @async_rate_limiter(max_qps=3, max_concurrent=10)
    async def get_queries(self, scenes: list[str]) -> list[list[dict]]:
        response = await self._call(
            "POST",
            "/v1/process-chunks",
            json={
                "scenes": scenes,
                "chunk_size": len(scenes),
            },
        )
        descriptions: list[str] = response.get("data", {}).get("descriptions", [])

        query_groups: list[list[dict]] = []
        for desc_str in descriptions:
            try:
                desc_data = json.loads(desc_str)
            except Exception as parse_error:
                print(f"解析素材查询描述失败: {parse_error}")
                continue

            group: list[dict] = []
            for item in desc_data.get("queries", []):
                if not isinstance(item, dict):
                    continue
                description = str(item.get("description", "")).strip()
                if not description:
                    continue
                group.append(
                    {
                        "description": description,
                        "entities": item.get("entities") or [],
                        "s_entities": item.get("s_entities") or [],
                        "name": item.get("name") or [],
                        "brand": item.get("brand") or [],
                        "location": item.get("location") or [],
                        "year": item.get("year") or [],
                    }
                )
            if group:
                query_groups.append(group)

        return query_groups

    @async_rate_limiter(max_qps=3, max_concurrent=20)
    async def search_videos(
        self, queries: list[dict], audio_duration_ms: int, top_k: int
    ) -> list[SearchVideo]:
        queries_dict_list: list[dict] = []
        for raw_query in queries:
            if isinstance(raw_query, dict):
                description = str(raw_query.get("description", "")).strip()
                if not description:
                    continue
                queries_dict_list.append(
                    {
                        "description": description,
                        "entities": raw_query.get("entities") or [],
                        "s_entities": raw_query.get("s_entities") or [],
                        "name": raw_query.get("name") or [],
                        "brand": raw_query.get("brand") or [],
                        "location": raw_query.get("location") or [],
                        "year": raw_query.get("year") or [],
                    },
                )
            else:
                description = str(raw_query).strip()
                if not description:
                    continue
                queries_dict_list.append(
                    {
                        "description": description,
                        "entities": [[description], [1]],
                        "s_entities": [],
                        "name": [],
                        "brand": [],
                        "location": [],
                        "year": [],
                    },
                )

        if not queries_dict_list:
            raise ValueError("素材查询列表为空")

        scene = {
            "sentence": "1995年6月28日 (小汉格顿事件后第七天) 校长办公室",
            "description": "一间古老而庄重的校长办公室内摆放着一张木质办公桌的中景镜头",
            "rerank_article": "1995年6月28日 (小汉格顿事件后第七天) 校长办公室哈利在通往校长办公室的石像鬼前方一面恰到好处的镜子前停下脚步。他已经迟到了，不过由于此刻对邓布利多教授有些不满，他认为整理仪容比准时更重要，于是花时间调整了一下绿银相间的领带，理了理几缕散乱的头发。波特家族以其难以驾驭的乱发闻名，这也是他庆幸自己不再带着这个姓氏的诸多原因之一。",
            "previous_sentence": "",
            "queries": queries_dict_list,
        }
        scene_str = json.dumps(scene, ensure_ascii=False)

        response = await self._call(
            "POST",
            "/v1/pick-video",
            json={
                "scene": scene_str,
                "tts_duration_ms": audio_duration_ms * 2,
                "top_k": top_k,
            },
        )
        clips = response.get("data", {}).get("clips", [])
        search_videos: list[SearchVideo] = []
        for c in clips:
            v = SearchVideo.model_validate(c)
            search_videos.append(v)
        return search_videos

    @async_rate_limiter(max_qps=3, max_concurrent=10)
    async def get_audio(self, text: str) -> Audio:
        response = await self._call(
            "POST",
            "/v1/get-audio",
            json={
                "text": text,
                "voice_id": "male-qn-jingying",
                "voice_engine": "minimax",
            },
            timeout=60,
        )
        return Audio.model_validate(response.get("data", {}))

    @retry(stop=stop_after_attempt(3), reraise=True)
    async def _call(
        self, method: str, path: str, json: dict, timeout: float = 90
    ) -> dict:
        """
        method: HTTP method (e.g., 'POST')
        path: API path
        json: request body
        timeout: request timeout in seconds (default 90)
        """

        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {"x1-bilispy-color": "agent-pick"}
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(method, url, json=json, headers=headers)
            response.raise_for_status()
            response_dict = response.json()
            code = response_dict.get("code", 0)
            message = response_dict.get("message", "")
            trace_id = response.headers.get("X-Bili-Trace-Id", "")
            if code != 0:
                raise Exception(
                    f"API call failed: {message} (code: {code}, trace_id: {trace_id})"
                )
            return response_dict


def srt_entries_to_srt_text(srt_entries: list[SRTEntry]) -> str:
    srt_lines = []
    for index, entry in enumerate(srt_entries, start=1):
        start_time = format_srt_time(entry.start_time)
        end_time = format_srt_time(entry.end_time)
        srt_lines.append(f"{index}")
        srt_lines.append(f"{start_time} --> {end_time}")
        srt_lines.append(entry.text)
        srt_lines.append("")  # 空行分隔条目
    return "\n".join(srt_lines)


def format_srt_time(milliseconds: float) -> str:
    total_seconds = int(milliseconds / 1000)
    ms = int(milliseconds % 1000)
    seconds = total_seconds % 60
    total_minutes = total_seconds // 60
    minutes = total_minutes % 60
    hours = total_minutes // 60
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def adjust_srt_timing(audio_segments: list[dict]) -> tuple[list[str], list[dict]]:
    """
    调整字幕时间轴，确保连续性

    参数:
        audio_segments: 音频片段列表，每个包含 srt_text, duration_ms, url

    返回:
        (调整后的字幕文本列表, 调整后的音频片段列表)
    """
    adjusted_srts = []
    adjusted_segments = []
    time_offset = 0

    for idx, seg in enumerate(audio_segments):
        srt_text = seg.get("srt_text", "")
        duration_ms = seg.get("duration_ms", 0)

        # 解析原始字幕文本
        lines = srt_text.strip().split("\n")
        if len(lines) < 3:
            adjusted_srts.append(srt_text)
            adjusted_segments.append(seg)
            time_offset += duration_ms
            continue

        # 提取字幕文本内容（跳过序号和时间轴）
        subtitle_text = "\n".join(lines[2:])

        # 计算新的时间轴
        start = time_offset
        end = time_offset + duration_ms
        start_str = format_srt_time(start)
        end_str = format_srt_time(end)

        # 生成新的字幕条目
        adjusted_srt = f"{idx + 1}\n{start_str} --> {end_str}\n{subtitle_text}\n"

        # 更新片段信息
        seg = dict(seg)
        seg["srt_text"] = adjusted_srt

        adjusted_srts.append(adjusted_srt)
        adjusted_segments.append(seg)
        time_offset += duration_ms

    return adjusted_srts, adjusted_segments


async def generate_audio(sentences: list[str]) -> list[GeneratedAudioSegment]:
    """
    根据句子列表生成多个音频片段，并返回结构化结果

    参数:
        sentences: 句子列表

    返回:
        各句子的音频片段列表
    """
    if not sentences:
        raise ValueError("句子列表不能为空")

    voice = {"extra": '{"voice": "male-qn-jingying"}'}

    caller = Caller()

    async def process_sentence(idx, text):
        print(f"生成音频 {idx + 1}/{len(sentences)}: {text}")
        try:
            audio_result = await caller.get_audio(text, voice)
            return {
                "url": audio_result.audio_url,
                "srt_text": audio_result.get_srt_text(),
                "duration_ms": audio_result.duration_seconds,
            }
        except Exception as e:
            print(f"生成音频失败: {text} -> {e}")
            raise Exception(f"音频生成失败: {str(e)}")

    tasks = [process_sentence(idx, text) for idx, text in enumerate(sentences)]
    audio_segments = await asyncio.gather(*tasks)

    # 调整字幕时间轴
    _, adjusted_audio_segments = adjust_srt_timing(list(audio_segments))

    if len(adjusted_audio_segments) != len(sentences):
        raise RuntimeError("音频片段数量与句子数量不一致")

    return [
        GeneratedAudioSegment(
            sentence=sentence,
            url=segment["url"],
            duration_ms=segment["duration_ms"],
            srt_text=segment["srt_text"],
        )
        for sentence, segment in zip(sentences, adjusted_audio_segments)
    ]
