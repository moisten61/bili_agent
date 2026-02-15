# Tool 的 Description 来源详解

## 核心答案

**Tool 的 description 来自函数的 docstring（文档字符串）**

---

## 详细说明

### 1. @tool 装饰器的工作原理

```python
# .venv/.../agno/tools/decorator.py

def tool(*args, **kwargs):
    def decorator(func: F) -> Function:
        # 创建 Function 实例
        tool_config = {
            "name": kwargs.get("name", func.__name__),
            "description": kwargs.get(
                "description", 
                get_entrypoint_docstring(wrapper)  # 👈 关键：从 docstring 获取
            ),
            ...
        }
        
        function = Function(**tool_config)
        return function
    
    return decorator
```

**逻辑**:
1. 如果 `@tool(description="...")` 显式提供了 description，使用提供的值
2. 否则，调用 `get_entrypoint_docstring(wrapper)` 从函数的 docstring 提取

### 2. get_entrypoint_docstring 函数

```python
# .venv/.../agno/tools/function.py

def get_entrypoint_docstring(entrypoint: Callable) -> str:
    from inspect import getdoc
    from docstring_parser import parse
    
    # 获取函数的 docstring
    docstring = getdoc(entrypoint)
    if not docstring:
        return ""
    
    # 解析 docstring
    parsed_doc = parse(docstring)
    
    # 组合短描述和长描述
    lines = []
    if parsed_doc.short_description:
        lines.append(parsed_doc.short_description)
    if parsed_doc.long_description:
        lines.extend(parsed_doc.long_description.split("\n"))
    
    return "\n".join(lines)
```

**工作流程**:
1. 使用 `inspect.getdoc()` 获取函数的 docstring
2. 使用 `docstring_parser.parse()` 解析 docstring
3. 提取 `short_description` 和 `long_description`
4. 组合成完整的 description

---

## 实际示例

### 示例 1: llm_write_file

```python
# agent/tools/document.py

@tool
async def llm_write_file(
    prompt: str,
    filename: str = "output",
    file_type: str = "markdown",
    system_prompt: str = "",
    run_context: RunContext = None,
) -> str:
    """
    使用LLM流式生成文件内容并写入临时文件。

    该工具会调用独立的LLM来根据提示生成文件内容，内容会流式写入并实时显示在用户界面右侧。
    生成完成后，文件会保存到临时目录并返回文件链接。

    Args:
        prompt: 生成文件内容的提示词，描述需要生成什么样的内容
        filename: 文件名（不含扩展名），默认为"output"
        file_type: 文件类型，支持: markdown, python, javascript, typescript, json, yaml, html, css, text
        system_prompt: 可选的系统提示词，用于定制LLM的行为
        run_context: 运行上下文，由agno框架自动注入，包含session_id等信息

    Returns:
        JSON字符串，包含文件信息和下载链接

    使用示例:
        llm_write_file(
            prompt="生成一份关于奶酪的视频创作规划书，包含项目概述、创意方向、场景规划",
            filename="创作规划书",
            file_type="markdown",
            system_prompt="你是一个专业的视频创作规划专家"
        )
    """
    # 函数实现
    ...
```

**提取的 description**:

```
使用LLM流式生成文件内容并写入临时文件。

该工具会调用独立的LLM来根据提示生成文件内容，内容会流式写入并实时显示在用户界面右侧。
生成完成后，文件会保存到临时目录并返回文件链接。
```

**注意**:
- `Args:`, `Returns:`, `使用示例:` 等部分不会包含在 description 中
- 只有 docstring 的前面部分（short + long description）会被提取

### 示例 2: http_request

```python
# agent/tools/http.py

async def http_request(
    endpoint: str,
    method: str = "POST",
    data: Optional[dict] = None,
    params: Optional[dict] = None,
    headers: Optional[dict] = None,
    base_url: Optional[str] = None,
) -> dict:
    """
    通用 HTTP 请求工具

    用于调用外部 API 服务，由 skill 指定具体的端点和参数。

    Args:
        endpoint: API 端点路径（如 "/api/generate_speech"）
        method: HTTP 方法（GET, POST, PUT, DELETE）
        data: 请求体数据（JSON 格式）
        params: URL 查询参数
        headers: 自定义请求头
        base_url: API 服务基础 URL（默认使用环境变量 API_SERVICE_URL）

    Returns:
        API 响应数据（字典格式）

    Example:
        result = await http_request(
            endpoint="/api/generate_speech",
            method="POST",
            data={"text": "你好", "voice_id": "male-qn-jingying"}
        )
    """
    # 函数实现
    ...
```

**提取的 description**:

```
通用 HTTP 请求工具

用于调用外部 API 服务，由 skill 指定具体的端点和参数。
```

### 示例 3: manage_video_clips

```python
# agent/tools/video_clips.py

@tool
async def manage_video_clips(
    action: Literal["create", "update", "delete", "get", "replace"],
    clips: Optional[List[dict]] = None,
    clip_id: Optional[int] = None,
    run_context: RunContext = None,
) -> str:
    """管理视频分镜数据的通用工具。支持创建、更新、删除、查询和替换视频分镜。

    该工具允许Agent操作存储在数据库中的视频分镜数据，包括分镜编号、时长、文本内容等信息。

    Args:
        action(str): 操作类型
            - "create": 创建单个视频分镜（需要提供clips列表，只使用第一个元素）
            - "update": 更新指定的视频分镜（需要提供clip_id和clips列表）
            - "delete": 删除指定的视频分镜（需要提供clip_id）
            - "get": 获取会话的所有视频分镜
            - "replace": 替换会话的所有视频分镜（先删除后创建，需要提供clips列表）
        clips(Optional[List[dict]]): 视频分镜数据列表，每个元素包含：
            - clip_number: 分镜编号（如："镜01", "镜02"）
            - duration_ms: 分镜时长（毫秒）
            - text: 分镜文本内容
            - thumbnail_url: 缩略图URL（可选）
            - start_time_ms: 起始时间（毫秒，可选，默认0）
            - sort_order: 排序顺序（可选，默认0）
        clip_id(Optional[int]): 视频分镜ID，用于update和delete操作

    Returns:
        JSON字符串，包含操作结果和数据

    使用示例:
        manage_video_clips(
            action="replace",
            clips=[...]
        )
    """
    # 函数实现
    ...
```

**提取的 description**:

```
管理视频分镜数据的通用工具。支持创建、更新、删除、查询和替换视频分镜。

该工具允许Agent操作存储在数据库中的视频分镜数据，包括分镜编号、时长、文本内容等信息。
```

---

## Docstring 格式规范

### 推荐格式（Google Style）

```python
@tool
async def my_tool(
    param1: str,
    param2: int = 10,
    run_context: RunContext = None,
) -> str:
    """工具的简短描述（一行）。

    工具的详细描述，可以多行。
    解释工具的用途、工作原理等。

    Args:
        param1: 参数1的描述
        param2: 参数2的描述
        run_context: 运行上下文（自动注入）

    Returns:
        返回值的描述

    使用示例:
        result = await my_tool(param1="value", param2=20)
    """
    # 实现
    ...
```

**提取结果**:
```
工具的简短描述（一行）。

工具的详细描述，可以多行。
解释工具的用途、工作原理等。
```

### 最小格式

```python
@tool
def simple_tool(param: str) -> str:
    """这是一个简单工具的描述"""
    return param
```

**提取结果**:
```
这是一个简单工具的描述
```

---

## 显式指定 Description

如果不想使用 docstring，可以显式指定：

```python
@tool(description="这是显式指定的描述")
async def my_tool(param: str) -> str:
    """这个 docstring 会被忽略"""
    return param
```

**最终 description**:
```
这是显式指定的描述
```

---

## LLM 看到的完整 Tool Schema

### 从 Docstring 生成的 Schema

```python
# 源代码
@tool
async def llm_write_file(
    prompt: str,
    filename: str = "output",
    file_type: str = "markdown",
    system_prompt: str = "",
    run_context: RunContext = None,
) -> str:
    """
    使用LLM流式生成文件内容并写入临时文件。

    该工具会调用独立的LLM来根据提示生成文件内容，内容会流式写入并实时显示在用户界面右侧。
    生成完成后，文件会保存到临时目录并返回文件链接。

    Args:
        prompt: 生成文件内容的提示词，描述需要生成什么样的内容
        filename: 文件名（不含扩展名），默认为"output"
        file_type: 文件类型，支持: markdown, python, javascript, typescript, json, yaml, html, css, text
        system_prompt: 可选的系统提示词，用于定制LLM的行为
        run_context: 运行上下文，由agno框架自动注入，包含session_id等信息

    Returns:
        JSON字符串，包含文件信息和下载链接
    """
    ...
```

### LLM 接收到的 Tool Schema

```json
{
    "type": "function",
    "function": {
        "name": "llm_write_file",
        "description": "使用LLM流式生成文件内容并写入临时文件。\n\n该工具会调用独立的LLM来根据提示生成文件内容，内容会流式写入并实时显示在用户界面右侧。\n生成完成后，文件会保存到临时目录并返回文件链接。",
        "parameters": {
            "type": "object",
            "properties": {
                "prompt": {
                    "type": "string",
                    "description": "生成文件内容的提示词，描述需要生成什么样的内容"
                },
                "filename": {
                    "type": "string",
                    "default": "output",
                    "description": "文件名（不含扩展名），默认为\"output\""
                },
                "file_type": {
                    "type": "string",
                    "default": "markdown",
                    "description": "文件类型，支持: markdown, python, javascript, typescript, json, yaml, html, css, text"
                },
                "system_prompt": {
                    "type": "string",
                    "default": "",
                    "description": "可选的系统提示词，用于定制LLM的行为"
                }
            },
            "required": ["prompt"]
        }
    }
}
```

**注意**:
- `run_context` 参数不会出现在 schema 中（Agno 自动过滤）
- `Args:` 部分的描述会被提取到 `parameters.properties` 中
- `Returns:` 部分不会出现在 schema 中

---

## 参数描述的提取

### 参数描述来自 Args 部分

```python
@tool
def my_tool(param1: str, param2: int) -> str:
    """工具描述

    Args:
        param1: 这是参数1的描述
        param2: 这是参数2的描述

    Returns:
        返回值描述
    """
    ...
```

**生成的 parameters**:

```json
{
    "type": "object",
    "properties": {
        "param1": {
            "type": "string",
            "description": "这是参数1的描述"
        },
        "param2": {
            "type": "integer",
            "description": "这是参数2的描述"
        }
    },
    "required": ["param1", "param2"]
}
```

---

## 最佳实践

### 1. 写清晰的 Docstring

```python
@tool
async def my_tool(param: str) -> str:
    """简短的一行描述。

    详细的多行描述，解释：
    - 工具的用途
    - 工作原理
    - 注意事项

    Args:
        param: 参数描述，要清晰明确

    Returns:
        返回值描述

    使用示例:
        result = await my_tool(param="value")
    """
    ...
```

### 2. 保持 Description 简洁

- 第一行应该是简短的摘要（一句话）
- 详细描述放在第二段
- 避免过长的描述（LLM 的 token 有限）

### 3. 参数描述要具体

```python
# ❌ 不好
"""
Args:
    data: 数据
"""

# ✅ 好
"""
Args:
    data: 视频分镜数据列表，每个元素包含 clip_number, duration_ms, text 等字段
"""
```

### 4. 使用类型提示

```python
# 类型提示会自动转换为 JSON Schema
async def my_tool(
    text: str,                          # → "type": "string"
    count: int = 10,                    # → "type": "integer", "default": 10
    options: Optional[dict] = None,     # → "type": "object"
    items: List[str] = [],              # → "type": "array", "items": {"type": "string"}
) -> str:
    ...
```

---

## 总结

**Tool 的 description 来源**:

1. **优先级 1**: `@tool(description="...")` 显式指定
2. **优先级 2**: 函数的 docstring（自动提取）

**提取规则**:
- 使用 `docstring_parser` 解析 docstring
- 提取 `short_description` + `long_description`
- `Args:`, `Returns:`, `Example:` 等部分不包含在 description 中
- 参数描述从 `Args:` 部分提取到 `parameters.properties`

**最佳实践**:
- 写清晰、简洁的 docstring
- 第一行是简短摘要
- 详细描述放在第二段
- 参数描述要具体明确
- 使用类型提示辅助生成 schema
