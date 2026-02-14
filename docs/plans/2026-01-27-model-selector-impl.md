# Model Selector Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 实现模型选择器功能，支持按 Agent 配置不同的 LLM 模型（Gemini、DeepSeek 等）

**Architecture:** 工厂 + 适配器模式。通过 TOML 配置文件管理各 Agent 的模型配置，ModelFactory 根据配置创建对应的模型实例，不同模型提供商通过适配器统一封装。

**Tech Stack:** Python 3.10+, agno, tomllib (Python 3.11+ built-in), pydantic

---

## Task 1: 创建配置文件和配置加载模块

**Files:**
- Create: `config/models.toml`
- Create: `helper/model_selector/__init__.py`
- Create: `helper/model_selector/config.py`

**Step 1: 创建配置目录和 TOML 配置文件**

```bash
mkdir -p config
```

创建 `config/models.toml`:

```toml
# 全局默认模型配置
[default]
provider = "gemini"
model = "gemini-2.5-flash"

# 各 Agent 的模型配置
[agents.plan]
provider = "gemini"
model = "gemini-3.0-pro"

[agents.video]
provider = "gemini"
model = "gemini-3.0-pro"

[agents.review]
provider = "gemini"
model = "gemini-3.0-pro"

# 模型提供商配置
[providers.gemini]
api_key_env = "GEMINI_API_KEY"
api_key_default = "bsk-f0c5e3f33439d33de1d6e692971ebd8a"
base_url = "http://llmapi.bilibili.co/v1/gemini"

[providers.openai]
api_key_env = "OPENAI_API_KEY"
api_key_default = ""
base_url = "https://api.deepseek.com"
```

**Step 2: 创建 model_selector 包初始化文件**

创建 `helper/model_selector/__init__.py`:

```python
"""Model selector module for multi-model support."""

from helper.model_selector.factory import ModelFactory, get_model

__all__ = ["ModelFactory", "get_model"]
```

**Step 3: 创建配置加载模块**

创建 `helper/model_selector/config.py`:

```python
"""Configuration loading and parsing for model selector."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import tomllib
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
    """Load and parse the models configuration file.

    Args:
        path: Path to the TOML config file. Defaults to config/models.toml
              relative to project root.

    Returns:
        Parsed ModelsConfig object.

    Raises:
        FileNotFoundError: If config file doesn't exist.
        ValueError: If config is invalid.
    """
    if path is None:
        # Find project root (where config/ directory should be)
        current = Path(__file__).resolve()
        # Go up from helper/model_selector/config.py to project root
        project_root = current.parent.parent.parent
        path = project_root / "config" / "models.toml"
    else:
        path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, "rb") as f:
        data = tomllib.load(f)

    # Parse default config
    default_data = data.get("default", {})
    if not default_data:
        raise ValueError("Missing 'default' section in config")

    default = ModelConfig(
        provider=default_data.get("provider", "gemini"),
        model=default_data.get("model", "gemini-2.5-flash"),
    )

    # Parse agents config
    agents: dict[str, ModelConfig] = {}
    for agent_name, agent_data in data.get("agents", {}).items():
        agents[agent_name] = ModelConfig(
            provider=agent_data.get("provider", default.provider),
            model=agent_data.get("model", default.model),
        )

    # Parse providers config
    providers: dict[str, ProviderConfig] = {}
    for provider_name, provider_data in data.get("providers", {}).items():
        providers[provider_name] = ProviderConfig(
            api_key=_resolve_api_key(provider_data),
            base_url=provider_data.get("base_url", ""),
        )

    return ModelsConfig(default=default, agents=agents, providers=providers)


# Cached config instance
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
```

**Step 4: Commit**

```bash
git add config/models.toml helper/model_selector/__init__.py helper/model_selector/config.py
git commit -m "feat(model-selector): add config loading module

- Add TOML config file for model settings
- Support per-agent model configuration
- Support environment variable override for API keys"
```

---

## Task 2: 创建适配器基类和 Gemini 适配器

**Files:**
- Create: `helper/model_selector/providers/__init__.py`
- Create: `helper/model_selector/providers/base.py`
- Create: `helper/model_selector/providers/gemini.py`

**Step 1: 创建 providers 包初始化文件**

创建 `helper/model_selector/providers/__init__.py`:

```python
"""Model providers for different LLM backends."""

from helper.model_selector.providers.base import BaseModelProvider
from helper.model_selector.providers.gemini import GeminiProvider
from helper.model_selector.providers.openai import OpenAIProvider

__all__ = ["BaseModelProvider", "GeminiProvider", "OpenAIProvider"]
```

**Step 2: 创建适配器基类**

创建 `helper/model_selector/providers/base.py`:

```python
"""Base class for model providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from helper.model_selector.config import ProviderConfig


class BaseModelProvider(ABC):
    """Abstract base class for model providers.

    Each provider implementation handles the specifics of creating
    model instances for a particular LLM backend (Gemini, OpenAI, etc.).
    """

    @abstractmethod
    def create_model(self, model_id: str, config: ProviderConfig) -> Any:
        """Create and return an agno-compatible model instance.

        Args:
            model_id: The model identifier (e.g., "gemini-2.5-flash")
            config: Provider configuration with API key and base URL

        Returns:
            An agno-compatible model instance that can be used with Agent.
        """
        pass
```

**Step 3: 创建 Gemini 适配器**

创建 `helper/model_selector/providers/gemini.py`:

```python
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
        """Create a Gemini model instance.

        Args:
            model_id: Gemini model identifier (e.g., "gemini-2.5-flash")
            config: Provider config with API key and base URL

        Returns:
            Configured Gemini model instance.
        """
        client_params = {
            "http_options": HttpOptions(
                base_url=config.base_url,
                api_version="",
                base_url_resource_scope=ResourceScope.COLLECTION,
            ),
        }
        return Gemini(id=model_id, client_params=client_params)
```

**Step 4: Commit**

```bash
git add helper/model_selector/providers/
git commit -m "feat(model-selector): add provider base class and Gemini adapter

- Define BaseModelProvider abstract interface
- Implement GeminiProvider for Google Gemini models"
```

---

## Task 3: 创建 OpenAI 适配器

**Files:**
- Create: `helper/model_selector/providers/openai.py`

**Step 1: 创建 OpenAI 适配器**

创建 `helper/model_selector/providers/openai.py`:

```python
"""OpenAI-compatible model provider implementation."""

from __future__ import annotations

from typing import Any

from agno.models.openai import OpenAIChat

from helper.model_selector.config import ProviderConfig
from helper.model_selector.providers.base import BaseModelProvider


class OpenAIProvider(BaseModelProvider):
    """Provider for OpenAI-compatible models (OpenAI, DeepSeek, etc.)."""

    def create_model(self, model_id: str, config: ProviderConfig) -> Any:
        """Create an OpenAI-compatible model instance.

        Args:
            model_id: Model identifier (e.g., "deepseek-chat", "gpt-4")
            config: Provider config with API key and base URL

        Returns:
            Configured OpenAIChat model instance.
        """
        return OpenAIChat(
            id=model_id,
            api_key=config.api_key,
            base_url=config.base_url,
        )
```

**Step 2: Commit**

```bash
git add helper/model_selector/providers/openai.py
git commit -m "feat(model-selector): add OpenAI-compatible provider

- Support DeepSeek and other OpenAI-compatible APIs"
```

---

## Task 4: 创建 ModelFactory 核心逻辑

**Files:**
- Create: `helper/model_selector/factory.py`

**Step 1: 创建工厂模块**

创建 `helper/model_selector/factory.py`:

```python
"""Model factory for creating LLM model instances."""

from __future__ import annotations

from typing import Any

from helper.model_selector.config import (
    ModelsConfig,
    get_config,
)
from helper.model_selector.providers.base import BaseModelProvider
from helper.model_selector.providers.gemini import GeminiProvider
from helper.model_selector.providers.openai import OpenAIProvider


class ModelFactory:
    """Factory for creating model instances based on configuration.

    This factory reads configuration and creates appropriate model
    instances for each agent, using the correct provider adapter.
    """

    def __init__(self, config: ModelsConfig | None = None):
        """Initialize the factory.

        Args:
            config: Optional config override. If not provided,
                    loads from default config file.
        """
        self._config = config or get_config()
        self._providers: dict[str, BaseModelProvider] = {
            "gemini": GeminiProvider(),
            "openai": OpenAIProvider(),
        }

    def get_model(self, agent_name: str | None = None) -> Any:
        """Get a model instance for the specified agent.

        Args:
            agent_name: Name of the agent (e.g., "plan", "video", "review").
                       If None, returns the default model.

        Returns:
            An agno-compatible model instance.

        Raises:
            ValueError: If provider is not supported.
        """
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
        """Register a custom provider.

        Args:
            name: Provider name to register.
            provider: Provider instance.
        """
        self._providers[name] = provider


# Global factory instance
_factory: ModelFactory | None = None


def get_model(agent_name: str | None = None) -> Any:
    """Convenience function to get a model for an agent.

    Args:
        agent_name: Name of the agent. If None, returns default model.

    Returns:
        An agno-compatible model instance.
    """
    global _factory
    if _factory is None:
        _factory = ModelFactory()
    return _factory.get_model(agent_name)


def reset_factory() -> None:
    """Reset the global factory instance. Useful for testing."""
    global _factory
    _factory = None
```

**Step 2: Commit**

```bash
git add helper/model_selector/factory.py
git commit -m "feat(model-selector): add ModelFactory core logic

- Create model instances based on agent configuration
- Support provider registration for extensibility
- Provide get_model() convenience function"
```

---

## Task 5: 改造 PlanAgent

**Files:**
- Modify: `subagents/plan/plan.py`

**Step 1: 更新 PlanAgent 导入和初始化**

在 `subagents/plan/plan.py` 中:

将第 11 行:
```python
from helper.genai_client import get_gemini_model
```

替换为:
```python
from helper.model_selector import get_model
```

将第 38 行:
```python
        self.model_id = os.getenv("GEMINI_MODEL_ID", "gemini-3.0-pro")
```

替换为:
```python
        self._model = get_model("plan")
```

**Step 2: 更新 create_first_plan 方法中的模型使用**

将第 158-165 行:
```python
        agent = Agent(
            name="Plan Creation Agent",
            model=get_gemini_model(self.model_id),
            output_schema=Plan,
            debug_mode=True,
            markdown=False,
            stream=False,
        )
```

替换为:
```python
        agent = Agent(
            name="Plan Creation Agent",
            model=self._model,
            output_schema=Plan,
            debug_mode=True,
            markdown=False,
            stream=False,
        )
```

**Step 3: 更新 edit_plan 方法中的模型使用**

将第 263-278 行:
```python
        agent = Agent(
            model=get_gemini_model(self.model_id),
            instructions=format_edit_plan_prompt(
                current_plan=f"当前有 {len(plan.scenes) if plan else 0} 个分镜",
                current_global_style=plan.global_style if plan else "",
            ),
            tools=[
                state_manager.get_all_scenes,
                state_manager.get_scenes_by_scene_numbers,
                state_manager.update_scene,
                state_manager.update_global_style,
                state_manager.merge_scenes,
                state_manager.replan_all_scenes,
            ],
            debug_mode=True,
        )
```

替换为:
```python
        agent = Agent(
            model=self._model,
            instructions=format_edit_plan_prompt(
                current_plan=f"当前有 {len(plan.scenes) if plan else 0} 个分镜",
                current_global_style=plan.global_style if plan else "",
            ),
            tools=[
                state_manager.get_all_scenes,
                state_manager.get_scenes_by_scene_numbers,
                state_manager.update_scene,
                state_manager.update_global_style,
                state_manager.merge_scenes,
                state_manager.replan_all_scenes,
            ],
            debug_mode=True,
        )
```

**Step 4: 更新 _rebuild_plan 方法中的模型使用**

将第 359-366 行:
```python
        agent = Agent(
            name="Plan Rebuild Agent",
            model=get_gemini_model(self.model_id),
            output_schema=Plan,
            debug_mode=True,
            markdown=False,
            stream=False,
        )
```

替换为:
```python
        agent = Agent(
            name="Plan Rebuild Agent",
            model=self._model,
            output_schema=Plan,
            debug_mode=True,
            markdown=False,
            stream=False,
        )
```

**Step 5: 移除未使用的 os 导入（如果不再需要）**

检查文件中是否还有其他 `os` 的使用。如果 `os.getenv` 在第 43 行还有使用，则保留 `import os`。

**Step 6: Commit**

```bash
git add subagents/plan/plan.py
git commit -m "refactor(plan): use model selector for LLM configuration

- Replace hardcoded Gemini model with get_model('plan')
- Model now configurable via config/models.toml"
```

---

## Task 6: 改造 VideoAgent

**Files:**
- Modify: `subagents/video/video.py`
- Modify: `subagents/orchestrator.py`

**Step 1: 更新 VideoAgent**

在 `subagents/video/video.py` 中:

将第 1-26 行替换为:
```python
"""Video Generation Skill Example with OpenAI streaming events."""

import sys
from pathlib import Path

from agno.agent import Agent
from pydantic import BaseModel

from helper.model_selector import get_model
from model.model import Scene
from subagents.video.prompt import VIDEO_AGENT_PROMPT
from subagents.video.tools.material_search import search_material
from subagents.video.tools.video_generation import generate_animation_video

PROJECT_ROOT = Path(__file__).parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
```

将第 29-46 行替换为:
```python
class VideoAgentResult(BaseModel):
    urls: list[str]


def new_video_agent() -> Agent:
    return Agent(
        name="Video Generation Agent",
        model=get_model("video"),
        tools=[search_material, generate_animation_video],
        output_schema=VideoAgentResult,
        debug_mode=True,
        instructions=VIDEO_AGENT_PROMPT,
        markdown=False,
        stream=True,
    )
```

**Step 2: 更新 orchestrator.py 中的 VideoAgent 调用**

在 `subagents/orchestrator.py` 中:

将第 11 行:
```python
from helper.genai_client import genai_client
```

删除（如果不再需要）。

将第 476-479 行:
```python
                async with genai_client() as llm_client:
                    video_agent = new_video_agent(
                        llm_client=llm_client
                    )  # create a new video agent instance
```

替换为:
```python
                video_agent = new_video_agent()
```

同时需要调整缩进，将后续的 `async for` 循环向左移动一级缩进。

**Step 3: Commit**

```bash
git add subagents/video/video.py subagents/orchestrator.py
git commit -m "refactor(video): use model selector for LLM configuration

- Remove llm_client parameter from new_video_agent()
- Model now configurable via config/models.toml
- Simplify orchestrator by removing genai_client context manager"
```

---

## Task 7: 改造 ReviewAgent

**Files:**
- Modify: `subagents/review/review.py`

**Step 1: 更新 ReviewAgent**

在 `subagents/review/review.py` 中:

将第 7 行:
```python
from helper.genai_client import genai_client
```

替换为:
```python
from helper.genai_client import gemini_client
```

将第 60 行:
```python
        async with httpx.AsyncClient() as http_client, genai_client() as llm_client:
```

替换为:
```python
        async with httpx.AsyncClient() as http_client:
            llm_client = gemini_client()
```

注意：ReviewAgent 使用的是底层 `genai.Client` 直接调用 `generate_content`，而不是 agno 的 Agent。需要保持原有方式，但可以考虑未来重构为使用 Agent。

将第 136 行的模型名称改为从配置读取（可选优化）:
```python
                    response = await llm_client.aio.models.generate_content(
                        model="gemini-3.0-pro",
```

**Step 2: Commit**

```bash
git add subagents/review/review.py
git commit -m "refactor(review): update genai client import

- ReviewAgent uses raw genai client for multimodal content
- Future: consider refactoring to use Agent abstraction"
```

---

## Task 8: 更新 genai_client.py 添加 deprecation 警告

**Files:**
- Modify: `helper/genai_client.py`

**Step 1: 添加 deprecation 警告**

在 `helper/genai_client.py` 第 1 行后添加:
```python
"""Shared factory helpers for Google GenAI clients.

DEPRECATED: For agent model configuration, use helper.model_selector instead.
This module is kept for backward compatibility with direct genai.Client usage.
"""

import warnings
```

在 `get_gemini_model` 函数开头添加警告:
```python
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
```

**Step 2: Commit**

```bash
git add helper/genai_client.py
git commit -m "chore: add deprecation warning to get_gemini_model

- Guide users to use helper.model_selector instead"
```

---

## Task 9: 添加 tomli 依赖（Python < 3.11 兼容）

**Files:**
- Modify: `pyproject.toml` (如果存在)

**Step 1: 检查并添加依赖**

如果项目使用 pyproject.toml，添加:
```toml
[project.dependencies]
tomli = { version = ">=2.0.0", python = "<3.11" }
```

或者如果使用 requirements.txt:
```
tomli>=2.0.0; python_version < "3.11"
```

**Step 2: Commit**

```bash
git add pyproject.toml  # 或 requirements.txt
git commit -m "chore: add tomli dependency for Python < 3.11"
```

---

## Task 10: 最终验证和清理

**Step 1: 验证所有导入正确**

```bash
cd /Users/alansun/workspace/bilibili/huasheng-agent-demo/.worktrees/feat-model-selector
python -c "from helper.model_selector import get_model; print(get_model('plan'))"
```

**Step 2: 运行现有测试（如果有）**

```bash
python -m pytest tests/ -v --tb=short 2>&1 || echo "Tests completed"
```

**Step 3: 创建最终合并提交（如果需要 squash）**

```bash
git log --oneline -10  # 查看提交历史
```
