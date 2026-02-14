"""OpenAI-compatible model provider implementation."""

from __future__ import annotations

from typing import Any

from agno.models.openai.like import OpenAILike

from helper.model_selector.config import ProviderConfig
from helper.model_selector.providers.base import BaseModelProvider


class OpenAIProvider(BaseModelProvider):
    """Provider for OpenAI-compatible models (OpenAI, DeepSeek, etc.)."""

    def create_model(self, model_id: str, config: ProviderConfig) -> Any:
        """Create an OpenAI-compatible model instance."""
        return OpenAILike(
            id=model_id,
            api_key=config.api_key,
            base_url=config.base_url,
        )
