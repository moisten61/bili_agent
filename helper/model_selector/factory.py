"""Model factory for creating LLM model instances."""

from __future__ import annotations

from typing import Any

from agno.models.base import Model

from helper.model_selector.config import (
    ModelsConfig,
    get_config,
)
from helper.model_selector.providers.base import BaseModelProvider
from helper.model_selector.providers.gemini import GeminiProvider
from helper.model_selector.providers.openai import OpenAIProvider


class ModelFactory:
    """Factory for creating model instances based on configuration."""

    def __init__(self, config: ModelsConfig | None = None):
        """Initialize the factory."""
        self._config = config or get_config()
        print("!!!!!!!!config:", self._config)
        self._providers: dict[str, BaseModelProvider] = {
            "gemini": GeminiProvider(),
            "openai": OpenAIProvider(),
        }

    def get_model(self, agent_name: str | None = None) -> Any:
        """Get a model instance for the specified agent."""
        # Get model config for agent, fallback to default
        if agent_name and agent_name in self._config.agents:
            model_config = self._config.agents[agent_name]
        else:
            model_config = self._config.default

        # Get provider config
        provider_name = model_config.provider
        if provider_name not in self._config.providers:
            raise ValueError(f"Provider '{provider_name}' not configured")

        provider_config = self._config.providers[provider_name]

        # Get provider adapter
        if provider_name not in self._providers:
            raise ValueError(f"Provider '{provider_name}' not supported")

        provider = self._providers[provider_name]

        # Create and return model
        return provider.create_model(model_config.model, provider_config)

    def register_provider(self, name: str, provider: BaseModelProvider) -> None:
        """Register a custom provider."""
        self._providers[name] = provider


# Global factory instance
_factory: ModelFactory | None = None


def get_model(agent_name: str | None = None) -> Model:
    """Convenience function to get a model for an agent."""
    global _factory
    if _factory is None:
        _factory = ModelFactory()
    return _factory.get_model(agent_name)


def reset_factory() -> None:
    """Reset the global factory instance. Useful for testing."""
    global _factory
    _factory = None
