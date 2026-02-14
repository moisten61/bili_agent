"""Gemini model provider implementation."""

from __future__ import annotations

from typing import Any

from agno.models.google import Gemini
from google.genai.types import HttpOptions, ResourceScope

from helper.model_selector.config import ProviderConfig
from helper.model_selector.providers.base import BaseModelProvider


class GeminiProvider(BaseModelProvider):
    """Provider for Google Gemini models."""

    def create_model(self, model_id: str, config: ProviderConfig) -> Any:
        """Create a Gemini model instance."""
        print(
            f"DEBUG: Creating Gemini model '{model_id}' with base_url='{config.base_url}', api_key='{config.api_key[:8]}...'"
        )
        client_params = {
            "http_options": HttpOptions(
                base_url=config.base_url,
                api_version="",
                base_url_resource_scope=ResourceScope.COLLECTION,
            ),
        }
        return Gemini(id=model_id, api_key=config.api_key, client_params=client_params)
