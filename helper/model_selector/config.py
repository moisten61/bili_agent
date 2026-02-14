"""Configuration loading and parsing for model selector."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import tomllib  # type: ignore
except ImportError:
    import tomli as tomllib  # Python < 3.11 fallback


@dataclass
class ProviderConfig:
    """Configuration for a model provider."""

    api_key: str
    base_url: str


@dataclass
class ModelConfig:
    """Configuration for a specific model."""

    provider: str
    model: str


@dataclass
class ModelsConfig:
    """Root configuration containing all model settings."""

    default: ModelConfig
    agents: dict[str, ModelConfig] = field(default_factory=dict)
    providers: dict[str, ProviderConfig] = field(default_factory=dict)


def _resolve_api_key(provider_data: dict[str, Any]) -> str:
    """Resolve API key from environment variable or default value."""
    env_var = provider_data.get("api_key_env", "")
    if env_var:
        env_value = os.getenv(env_var)
        if env_value:
            return env_value
    return provider_data.get("api_key_default", "")


def load_config(path: str | Path | None = None) -> ModelsConfig:
    """Load and parse the models configuration file."""
    if path is None:
        current = Path(__file__).resolve()
        project_root = current.parent.parent.parent
        path = project_root / "config" / "models.toml"
    else:
        path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, "rb") as f:
        data = tomllib.load(f)

    default_data = data.get("default", {})
    if not default_data:
        raise ValueError("Missing 'default' section in config")

    default = ModelConfig(
        provider=default_data.get("provider", "gemini"),
        model=default_data.get("model", "gemini-2.5-flash"),
    )

    agents: dict[str, ModelConfig] = {}
    for agent_name, agent_data in data.get("agents", {}).items():
        agents[agent_name] = ModelConfig(
            provider=agent_data.get("provider", default.provider),
            model=agent_data.get("model", default.model),
        )

    providers: dict[str, ProviderConfig] = {}
    for provider_name, provider_data in data.get("providers", {}).items():
        providers[provider_name] = ProviderConfig(
            api_key=_resolve_api_key(provider_data),
            base_url=provider_data.get("base_url", ""),
        )

    return ModelsConfig(default=default, agents=agents, providers=providers)


_config: ModelsConfig | None = None


def get_config() -> ModelsConfig:
    """Get cached config instance, loading if necessary."""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def reload_config(path: str | Path | None = None) -> ModelsConfig:
    """Force reload config from file."""
    global _config
    _config = load_config(path)
    return _config
