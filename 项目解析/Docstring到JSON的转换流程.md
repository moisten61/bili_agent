# Docstring 到 JSON Schema 的转换流程

## 核心答案

**是的，完全可以做到！** Agno 框架会自动将 Python 函数的 docstring 和类型提示转换为 JSON Schema。

---

## 完整转换流程

### 输入：Python 函数

```python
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

### 输出：JSON Schema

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
                    "description": "(str) 生成文件内容的提示词，描述需要生成什么样的内容"
                },
                "filename": {
                    "type": "string",
                    "description": "(str) 文件名（不含扩展名），默认为\"output\""
                },
                "file_type": {
                    "type": "string",
                    "description": "(str) 文件类型，支持: markdown, python, javascript, typescript, json, yaml, html, css, text"
                },
                "system_prompt": {
                    "type": "string",
                    "description": "(str) 可选的系统提示词，用于定制LLM的行为"
                }
            },
            "required": ["prompt"]
        }
    }
}
```

---

## 详细转换步骤

### 步骤 1: @tool 装饰器被调用

```python
# .venv/.../agno/tools/decorator.py

@tool
async def llm_write_file(...):
    """..."""
    ...

# 装饰器创建 Function 对象
function = Function(
    name="llm_write_file",
    description=get_entrypoint_docstring(wrapper),  # 提取 docstring
    entrypoint=wrapper,
)

# 调用 process_entrypoint() 处理参数
function.process_entrypoint()
```

### 步骤 2: 提取 Description

```python
# .venv/.../agno/tools/function.py

def get_entrypoint_docstring(entrypoint: Callable) -> str:
    from inspect import getdoc
    from docstring_parser import parse
    
    # 1. 获取原始 docstring
    docstring = getdoc(entrypoint)
    # docstring = """
    # 使用LLM流式生成文件内容并写入临时文件。
    # 
    # 该工具会调用独立的LLM来根据提示生成文件内容...
    # 
    # Args:
    #     prompt: 生成文件内容的提示词...
    # ...
    # """
    
    # 2. 解析 docstring
    parsed_doc = parse(docstring)
    
    # 3. 提取描述部分（不包括 Args, Returns 等）
    lines = []
    if parsed_doc.short_description:
        lines.append(parsed_doc.short_description)
        # "使用LLM流式生成文件内容并写入临时文件。"
    
    if parsed_doc.long_description:
        lines.extend(parsed_doc.long_description.split("\n"))
        # "该工具会调用独立的LLM来根据提示生成文件内容..."
    
    return "\n".join(lines)
    # 最终返回:
    # "使用LLM流式生成文件内容并写入临时文件。\n\n该工具会调用独立的LLM..."
```

### 步骤 3: 处理函数参数

```python
# .venv/.../agno/tools/function.py

def process_entrypoint(self):
    from inspect import signature, getdoc
    from typing import get_type_hints
    
    # 1. 获取函数签名
    sig = signature(self.entrypoint)
    # sig.parameters = {
    #     'prompt': <Parameter "prompt: str">,
    #     'filename': <Parameter "filename: str = 'output'">,
    #     'file_type': <Parameter "file_type: str = 'markdown'">,
    #     'system_prompt': <Parameter "system_prompt: str = ''">,
    #     'run_context': <Parameter "run_context: RunContext = None">,
    # }
    
    # 2. 获取类型提示
    type_hints = get_type_hints(self.entrypoint)
    # type_hints = {
    #     'prompt': <class 'str'>,
    #     'filename': <class 'str'>,
    #     'file_type': <class 'str'>,
    #     'system_prompt': <class 'str'>,
    #     'run_context': <class 'RunContext'>,
    #     'return': <class 'str'>
    # }
    
    # 3. 过滤掉特殊参数
    excluded_params = ["return", "agent", "team", "run_context", "self", ...]
    
    # 移除 run_context（框架自动注入）
    if "run_context" in type_hints:
        del type_hints["run_context"]
    
    # 4. 获取参数的类型提示
    param_type_hints = {
        name: type_hints.get(name) 
        for name in sig.parameters 
        if name not in excluded_params
    }
    # param_type_hints = {
    #     'prompt': <class 'str'>,
    #     'filename': <class 'str'>,
    #     'file_type': <class 'str'>,
    #     'system_prompt': <class 'str'>,
    # }
```

### 步骤 4: 解析参数描述

```python
    # 5. 解析 docstring 中的参数描述
    param_descriptions = {}
    
    if docstring := getdoc(self.entrypoint):
        parsed_doc = parse(docstring)
        # parsed_doc.params = [
        #     DocstringParam(arg_name='prompt', type_name='str', description='生成文件内容的提示词...'),
        #     DocstringParam(arg_name='filename', type_name='str', description='文件名...'),
        #     ...
        # ]
        
        for param in parsed_doc.params:
            param_name = param.arg_name
            param_type = param.type_name
            param_desc = param.description
            
            # 组合类型和描述
            param_descriptions[param_name] = f"({param_type}) {param_desc}"
            # param_descriptions = {
            #     'prompt': '(str) 生成文件内容的提示词，描述需要生成什么样的内容',
            #     'filename': '(str) 文件名（不含扩展名），默认为"output"',
            #     ...
            # }
```

### 步骤 5: 生成 JSON Schema

```python
    # 6. 调用 get_json_schema 生成 JSON Schema
    from agno.utils.json_schema import get_json_schema
    
    parameters = get_json_schema(
        type_hints=param_type_hints,
        param_descriptions=param_descriptions,
    )
    # parameters = {
    #     "type": "object",
    #     "properties": {
    #         "prompt": {
    #             "type": "string",
    #             "description": "(str) 生成文件内容的提示词..."
    #         },
    #         "filename": {
    #             "type": "string",
    #             "description": "(str) 文件名..."
    #         },
    #         ...
    #     }
    # }
```

### 步骤 6: 确定必需参数

```python
    # 7. 确定哪些参数是必需的（没有默认值）
    parameters["required"] = [
        name
        for name, param in sig.parameters.items()
        if param.default == param.empty  # 没有默认值
        and name not in excluded_params
    ]
    # parameters["required"] = ["prompt"]
    # 因为只有 prompt 没有默认值
    
    # 8. 保存到 Function 对象
    self.parameters = parameters
```

---

## 类型提示到 JSON 类型的映射

```python
# .venv/.../agno/utils/json_schema.py

def get_json_type_for_py_type(arg: str) -> str:
    """Python 类型 → JSON Schema 类型"""
    
    # 数字类型
    if arg in ("int", "float", "complex", "Decimal"):
        return "number"
    
    # 字符串类型
    elif arg in ("str", "string"):
        return "string"
    
    # 布尔类型
    elif arg in ("bool", "boolean"):
        return "boolean"
    
    # 空类型
    elif arg in ("NoneType", "None"):
        return "null"
    
    # 数组类型
    elif arg in ("list", "tuple", "set", "frozenset"):
        return "array"
    
    # 对象类型
    elif arg in ("dict", "mapping"):
        return "object"
    
    # 默认
    return "object"
```

### 复杂类型的处理

```python
# List[str] → {"type": "array", "items": {"type": "string"}}
# Dict[str, int] → {"type": "object", "additionalProperties": {"type": "number"}}
# Optional[str] → {"type": "string"} (可选参数不在 required 列表中)
# Union[str, int] → {"anyOf": [{"type": "string"}, {"type": "number"}]}
# Literal["a", "b"] → {"type": "string", "enum": ["a", "b"]}
```

---

## 实际示例：完整转换

### 输入函数

```python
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
        clips(Optional[List[dict]]): 视频分镜数据列表
        clip_id(Optional[int]): 视频分镜ID

    Returns:
        JSON字符串，包含操作结果和数据
    """
    ...
```

### 转换过程

```python
# 1. 提取 description
description = "管理视频分镜数据的通用工具。支持创建、更新、删除、查询和替换视频分镜。\n\n该工具允许Agent操作存储在数据库中的视频分镜数据，包括分镜编号、时长、文本内容等信息。"

# 2. 提取类型提示
type_hints = {
    'action': Literal["create", "update", "delete", "get", "replace"],
    'clips': Optional[List[dict]],
    'clip_id': Optional[int],
}

# 3. 提取参数描述
param_descriptions = {
    'action': '(str) 操作类型',
    'clips': '(Optional[List[dict]]) 视频分镜数据列表',
    'clip_id': '(Optional[int]) 视频分镜ID',
}

# 4. 生成 JSON Schema
parameters = {
    "type": "object",
    "properties": {
        "action": {
            "type": "string",
            "enum": ["create", "update", "delete", "get", "replace"],
            "description": "(str) 操作类型"
        },
        "clips": {
            "type": "array",
            "items": {"type": "object"},
            "description": "(Optional[List[dict]]) 视频分镜数据列表"
        },
        "clip_id": {
            "type": "integer",
            "description": "(Optional[int]) 视频分镜ID"
        }
    },
    "required": ["action"]  # 只有 action 没有默认值
}
```

### 最终输出

```json
{
    "type": "function",
    "function": {
        "name": "manage_video_clips",
        "description": "管理视频分镜数据的通用工具。支持创建、更新、删除、查询和替换视频分镜。\n\n该工具允许Agent操作存储在数据库中的视频分镜数据，包括分镜编号、时长、文本内容等信息。",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["create", "update", "delete", "get", "replace"],
                    "description": "(str) 操作类型"
                },
                "clips": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "(Optional[List[dict]]) 视频分镜数据列表"
                },
                "clip_id": {
                    "type": "integer",
                    "description": "(Optional[int]) 视频分镜ID"
                }
            },
            "required": ["action"]
        }
    }
}
```

---

## 关键代码位置

### 1. 装饰器入口
```
.venv/.../agno/tools/decorator.py
└─ def tool() → 创建 Function 对象
```

### 2. Docstring 提取
```
.venv/.../agno/tools/function.py
└─ def get_entrypoint_docstring() → 提取描述
```

### 3. 参数处理
```
.venv/.../agno/tools/function.py
└─ def process_entrypoint() → 处理参数和类型
```

### 4. JSON Schema 生成
```
.venv/.../agno/utils/json_schema.py
├─ def get_json_schema() → 生成完整 schema
├─ def get_json_schema_for_arg() → 处理单个参数
└─ def get_json_type_for_py_type() → 类型映射
```

---

## 如果 Docstring 混乱怎么办？

### 问题：Docstring 不规范

```python
@tool
def messy_tool(a, b, c):
    """
    这个工具做了一些事情
    参数a是第一个参数
    参数b是第二个
    c也有用
    """
    return a + b + c
```

### Agno 的处理方式

1. **Description 提取**：
   - 整个 docstring 都会被当作 description
   - 因为没有标准的 `Args:` 部分

2. **参数描述**：
   - 参数没有描述（因为没有 `Args:` 部分）
   - 只有类型信息（从类型提示获取）

3. **最终结果**：
```json
{
    "name": "messy_tool",
    "description": "这个工具做了一些事情\n参数a是第一个参数\n参数b是第二个\nc也有用",
    "parameters": {
        "type": "object",
        "properties": {
            "a": {"type": "object"},  // 没有类型提示，默认 object
            "b": {"type": "object"},
            "c": {"type": "object"}
        },
        "required": ["a", "b", "c"]
    }
}
```

### 最佳实践：使用规范的 Docstring

```python
@tool
def good_tool(a: str, b: int, c: float = 1.0) -> str:
    """这个工具做了一些事情。
    
    详细描述工具的功能。
    
    Args:
        a: 第一个参数的描述
        b: 第二个参数的描述
        c: 第三个参数的描述
    
    Returns:
        返回值的描述
    """
    return f"{a}: {b + c}"
```

---

## 总结

**Docstring 到 JSON 的转换是完全自动的**：

1. **@tool 装饰器**触发转换
2. **docstring_parser** 解析 docstring 结构
3. **inspect** 模块获取函数签名和类型提示
4. **get_json_schema** 生成 JSON Schema
5. 最终生成 LLM 可以理解的 Tool Schema

**关键点**：
- Description 来自 docstring 的前面部分（不包括 Args, Returns）
- 参数描述来自 `Args:` 部分
- 参数类型来自 Python 类型提示
- 必需参数根据是否有默认值自动判断
- `run_context` 等特殊参数会被自动过滤

**这就是为什么写好 docstring 很重要**：它直接影响 LLM 对工具的理解！
