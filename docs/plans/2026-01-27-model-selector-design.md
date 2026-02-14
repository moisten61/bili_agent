# 模型选择器设计文档

## 概述

实现模型选择器功能，支持按 Agent 配置不同的 LLM 模型（gemini-2.5-pro、gemini-2.5-flash、deepseek 等）。

## 需求

- 不同 Agent（PlanAgent、VideoAgent、ReviewAgent）可独立配置使用不同模型
- 使用 TOML 配置文件管理
- DeepSeek 通过 OpenAI 兼容接口接入
- 未配置的 Agent 使用全局默认模型

## 配置文件结构

路径：`config/models.toml`

```toml
# 全局默认模型配置
[default]
provider = "gemini"
model = "gemini-2.5-flash"

# 各 Agent 的模型配置
[agents.plan]
provider = "gemini"
model = "gemini-2.5-pro"

[agents.video]
provider = "gemini"
model = "gemini-2.5-flash"

[agents.review]
provider = "openai"  # DeepSeek 使用 OpenAI 兼容接口
model = "deepseek-chat"

# 模型提供商配置
[providers.gemini]
api_key = "bsk-xxx"
base_url = "http://llmapi.bilibili.co/v1/gemini"

[providers.openai]
api_key = "sk-xxx"
base_url = "https://api.deepseek.com"
```

## 模块结构

```
helper/
├── genai_client.py          # 现有文件，保留兼容
├── model_selector/
│   ├── __init__.py          # 导出 ModelFactory, get_model
│   ├── config.py            # 配置加载与解析
│   ├── factory.py           # ModelFactory 核心逻辑
│   └── providers/
│       ├── __init__.py
│       ├── base.py          # BaseModelProvider 抽象基类
│       ├── gemini.py        # Gemini 适配器
│       └── openai.py        # OpenAI/DeepSeek 适配器
```

## 类设计

### 配置类 (`config.py`)

```python
@dataclass
class ProviderConfig:
    api_key: str
    base_url: str

@dataclass
class ModelConfig:
    provider: str      # "gemini" | "openai"
    model: str         # 模型 ID

@dataclass
class ModelsConfig:
    default: ModelConfig
    agents: dict[str, ModelConfig]      # agent_name -> config
    providers: dict[str, ProviderConfig] # provider_name -> config

def load_config(path: str = "config/models.toml") -> ModelsConfig:
    """加载并解析配置文件，支持环境变量覆盖 API Key"""
```

### 抽象基类 (`providers/base.py`)

```python
class BaseModelProvider(ABC):
    @abstractmethod
    def create_model(self, model_id: str, config: ProviderConfig) -> Any:
        """创建并返回 agno 兼容的模型实例"""
```

### 工厂类 (`factory.py`)

```python
class ModelFactory:
    _config: ModelsConfig
    _providers: dict[str, BaseModelProvider]

    def get_model(self, agent_name: str | None = None) -> Any:
        """根据 agent 名称返回对应的模型实例"""
```

## 适配器实现

### Gemini 适配器

```python
from agno.models.google import Gemini
from google.genai.types import HttpOptions, ResourceScope

class GeminiProvider(BaseModelProvider):
    def create_model(self, model_id: str, config: ProviderConfig) -> Gemini:
        client_params = {
            "http_options": HttpOptions(
                base_url=config.base_url,
                api_version="",
                base_url_resource_scope=ResourceScope.COLLECTION,
            ),
        }
        return Gemini(id=model_id, client_params=client_params)
```

### OpenAI/DeepSeek 适配器

```python
from agno.models.openai import OpenAIChat

class OpenAIProvider(BaseModelProvider):
    def create_model(self, model_id: str, config: ProviderConfig) -> OpenAIChat:
        return OpenAIChat(
            id=model_id,
            api_key=config.api_key,
            base_url=config.base_url,
        )
```

## 使用示例

```python
from helper.model_selector import get_model

# 获取特定 Agent 的模型
plan_model = get_model("plan")      # 返回 Gemini 实例
review_model = get_model("review")  # 返回 OpenAI 实例

# 获取默认模型
default_model = get_model()
```

## 迁移策略

1. 新增 `helper/model_selector/` 模块，不影响现有代码
2. 保留 `genai_client.py` 保持向后兼容
3. 逐个 Agent 改造：`PlanAgent` → `VideoAgent` → `ReviewAgent`
4. 改造完成后，`genai_client.py` 可标记为 deprecated

## 需改造的文件

- `subagents/plan/plan.py`
- `subagents/video/video.py`
- `subagents/review/review.py`
- `subagents/orchestrator.py`（移除 `llm_client` 传递逻辑）
