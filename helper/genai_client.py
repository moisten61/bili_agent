"""Shared factory helpers for Google GenAI clients.

DEPRECATED: For agent model configuration, use helper.model_selector instead.
This module is kept for backward compatibility with direct genai.Client usage.
"""

from __future__ import annotations

import warnings
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Dict

from agno.models.google import Gemini  # type: ignore
from google import genai
from google.genai.types import HttpOptions, ResourceScope

DEFAULT_API_KEY = "bsk-f0c5e3f33439d33de1d6e692971ebd8a"
DEFAULT_BASE_URL = "http://llmapi.bilibili.co/v1/gemini"


def _build_gemini_client_kwargs() -> Dict[str, Any]:
    key = DEFAULT_API_KEY
    base_url = DEFAULT_BASE_URL

    client_kwargs = {
        "api_key": key,
        "vertexai": True,
        "http_options": HttpOptions(
            base_url=base_url,
            api_version="",
            base_url_resource_scope=ResourceScope.COLLECTION,
        ),
    }
    return client_kwargs


# 因为这一行代码只能这么做 https://github.com/agno-agi/agno/blame/main/libs/agno/agno/models/base.py#L806
# export GOOGLE_GENAI_USE_VERTEXAI=false
# export GOOGLE_API_KEY=bsk-f0c5e3f33439d33de1d6e692971ebd8a
# export GOOGLE_CLOUD_PROJECT=nothing
# export GOOGLE_CLOUD_LOCATION=nothing
def _build_gemini_client_kwargs_init() -> Dict[str, Any]:
    # key = DEFAULT_API_KEY
    base_url = DEFAULT_BASE_URL

    client_kwargs = {
        "http_options": HttpOptions(
            base_url=base_url,
            api_version="",
            base_url_resource_scope=ResourceScope.COLLECTION,
        ),
    }
    return client_kwargs


def gemini_client() -> genai.Client:
    """
    Return a shared Google GenAI client configured for Vertex streaming.

    Environment variables:
        GEMINI_API_KEY: optional override for the API key
        GENAI_BASE_URL: optional override for the service base URL
    """

    client_kwargs = _build_gemini_client_kwargs()
    client = genai.Client(**client_kwargs)
    return client


def get_gemini_model(model_id: str) -> Gemini:
    warnings.warn(
        "get_gemini_model is deprecated. Use helper.model_selector.get_model() instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    client_kwargs = _build_gemini_client_kwargs_init()
    return Gemini(
        id=model_id,
        client_params=client_kwargs,
    )


@asynccontextmanager
async def genai_client() -> AsyncIterator[genai.Client]:
    """
    Async context manager for Google GenAI client.

    Usage:
        async with get_async_genai_client() as aclient:
            response = await aclient.aio.models.generate_content(
                model='gemini-2.0-flash-exp',
                contents='Hello',
            )
    """
    client = gemini_client()
    try:
        yield client
    finally:
        await client.aio.aclose()
