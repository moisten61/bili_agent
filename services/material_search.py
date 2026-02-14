"""Public workflow entry point for material search."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List

import requests
from pydantic import BaseModel, ConfigDict, Field
from tenacity import retry, stop_after_attempt

logger = logging.getLogger(__name__)


class SentenceItem(BaseModel):
    text: str = Field(description="The sentence text to search for")
    audio_duration_ms: int = Field(
        description="The duration of the corresponding audio in milliseconds"
    )
    model_config = ConfigDict(extra="forbid")


class SentenceMaterialInput(BaseModel):
    sentences: List[SentenceItem] = Field(
        description="List of sentence items containing text and audio duration"
    )
    model_config = ConfigDict(extra="forbid")


class SearchVideo(BaseModel):
    uri: str
    duration: float
    cover: str
    fps: float


class MaterialSearcher:
    def __init__(self) -> None:
        self.base_url = "http://beats.bilibili.co/api/ttv_agent/"
        self.headers = {"x1-bilispy-color": "agent-pick"}

    async def search_materials(
        self,
        sentences: List[str],
        audio_durations_ms: List[int],
        top_k: int,
    ) -> Dict[str, Any]:
        results: List[Dict[str, Any]] = []

        sentence_durations: List[int] = []
        if audio_durations_ms is None:
            raise ValueError("audio_durations_ms is required")
        if not isinstance(audio_durations_ms, list):
            raise ValueError("audio_durations_ms must be a list matching sentences")
        if len(audio_durations_ms) != len(sentences):
            raise ValueError(
                "audio_durations_ms list length ({}) must match sentences length ({})".format(
                    len(audio_durations_ms), len(sentences)
                )
            )
        sentence_durations = audio_durations_ms

        for idx, sentence in enumerate(sentences):
            if not sentence.strip():
                continue

            try:
                queries = await self._get_queries([sentence])
                if not queries:
                    results.append(
                        {
                            "sentence": sentence,
                            "queries": [],
                            "videos": [],
                            "video_count": 0,
                            "error": "Failed to generate queries",
                        }
                    )
                    continue

                sentence_queries = queries[0] if queries else []

                duration_ms = sentence_durations[idx]

                videos = await self._search_videos(
                    queries=sentence_queries,
                    audio_duration_ms=duration_ms,
                    top_k=top_k,
                )

                results.append(
                    {
                        "sentence": sentence,
                        "queries": sentence_queries,
                        "videos": [video.model_dump() for video in videos],
                        "video_count": len(videos),
                    }
                )

            except Exception as exc:  # noqa: BLE001
                logger.error(f"Error searching materials for sentence: {exc}")
                results.append(
                    {
                        "sentence": sentence,
                        "queries": [],
                        "videos": [],
                        "video_count": 0,
                        "error": str(exc),
                    }
                )

        return {
            "status": "success",
            "results": results,
            "total_sentences": len(sentences),
        }

    async def _get_queries(self, scenes: List[str]) -> List[List[Dict[str, Any]]]:
        response = await self._call(
            "POST",
            "/v1/process-chunks",
            json={"scenes": scenes, "chunk_size": len(scenes)},
        )
        descriptions: List[str] = response.get("data", {}).get("descriptions", [])

        query_groups: List[List[Dict[str, Any]]] = []
        for desc_str in descriptions:
            try:
                desc_data = json.loads(desc_str)
            except Exception:
                continue

            group: List[Dict[str, Any]] = []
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

    async def _search_videos(
        self, queries: List[Dict[str, Any]], audio_duration_ms: int, top_k: int
    ) -> List[SearchVideo]:
        queries_dict_list: List[Dict[str, Any]] = []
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
                    }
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
                    }
                )

        if not queries_dict_list:
            raise ValueError("素材查询列表为空")

        main_description = (
            queries_dict_list[0]["description"] if queries_dict_list else ""
        )
        scene = {
            "sentence": main_description,
            "description": main_description,
            "rerank_article": main_description,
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
        search_videos: List[SearchVideo] = []
        for clip in clips:
            search_videos.append(SearchVideo.model_validate(clip))

        return search_videos

    @retry(stop=stop_after_attempt(3), reraise=True)
    async def _call(
        self, method: str, path: str, json: Dict[str, Any]
    ) -> Dict[str, Any]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        logger.info(f"🔍 Calling material search API: {method} {url}")
        response = await asyncio.to_thread(
            requests.request, method, url, json=json, headers=self.headers, timeout=120
        )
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


async def search_material(request: SentenceMaterialInput) -> list[str]:
    """根据句子内容检索视频素材，并返回 URL 列表。

    Args:
        request (SentenceMaterialInput): The request object containing sentences to search
    """

    normalized_entries: list[tuple[str, int]] = []
    for entry in request.sentences:
        text = str(entry.text).strip()
        if not text:
            continue
        normalized_entries.append((text, int(entry.audio_duration_ms)))

    if not normalized_entries:
        logger.warning("[search_material] no valid sentences found in the request")
        return []

    normalized_sentences = [text for text, _ in normalized_entries]
    normalized_durations = [duration for _, duration in normalized_entries]

    searcher = MaterialSearcher()

    # 暂时每个句子只取一个结果
    raw_result: Dict[str, Any] = await searcher.search_materials(
        normalized_sentences,
        audio_durations_ms=normalized_durations,
        top_k=1,
    )

    urls: List[str] = []
    for item in raw_result.get("results", []):
        videos = item.get("videos") or []
        if not videos:
            continue
        first_video = videos[0]
        uri = first_video.get("uri") if isinstance(first_video, dict) else None
        if uri:
            urls.append(str(uri))

    return urls


__all__ = ["search_material", "SentenceMaterialInput", "SentenceItem"]
