"""Base class for model providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from helper.model_selector.config import ProviderConfig


class BaseModelProvider(ABC):
    """Abstract base class for model providers."""

    @abstractmethod
    def create_model(self, model_id: str, config: ProviderConfig) -> Any:
        """Create and return an agno-compatible model instance."""
        pass
