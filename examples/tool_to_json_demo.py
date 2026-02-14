"""演示如何将 Python 函数（带 docstring）转换为 JSON Schema

这个文件展示了 Agno 框架如何自动完成这个转换过程
"""

import json
from typing import Optional
from agno.tools import tool
from agno.run import RunContext


# ============================================================
# 示例 1: 定义一个带 docstring 的工具函数
# ============================================================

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
    return json.dumps({"success": True, "filename": filename})


# ============================================================
# 示例 2: 查看 @tool 装饰器创建的 Function 对象
# ============================================================

print("=" * 80)
print("示例 1: 查看 Function 对象的属性")
print("=" * 80)

# llm_write_file 现在是一个 Function 对象，不再是普通函数
print(f"类型: {type(llm_write_file)}")
print(f"名称: {llm_write_file.name}")
print()

print("Description (从 docstring 提取):")
print(llm_write_file.description)
print()

print("Parameters (自动生成的 JSON Schema):")
print(json.dumps(llm_write_file.parameters, indent=2, ensure_ascii=False))
print()


# ============================================================
# 示例 3: 转换为 LLM 可用的格式
# ============================================================

print("=" * 80)
print("示例 2: 转换为 LLM 的 Tool Schema 格式")
print("=" * 80)

# 这是发送给 LLM 的格式（OpenAI/Gemini 标准格式）
tool_schema = {
    "type": "function",
    "function": {
        "name": llm_write_file.name,
        "description": llm_write_file.description,
        "parameters": llm_write_file.parameters,
    }
}

print(json.dumps(tool_schema, indent=2, ensure_ascii=False))
print()


# ============================================================
# 示例 4: 更简单的例子
# ============================================================

@tool
def simple_add(a: int, b: int) -> int:
    """将两个数字相加。
    
    Args:
        a: 第一个数字
        b: 第二个数字
    
    Returns:
        两数之和
    """
    return a + b


print("=" * 80)
print("示例 3: 简单函数的转换")
print("=" * 80)

print("原始 Python 函数:")
print("""
@tool
def simple_add(a: int, b: int) -> int:
    \"\"\"将两个数字相加。
    
    Args:
        a: 第一个数字
        b: 第二个数字
    \"\"\"
    return a + b
""")

print("转换后的 JSON Schema:")
simple_schema = {
    "type": "function",
    "function": {
        "name": simple_add.name,
        "description": simple_add.description,
        "parameters": simple_add.parameters,
    }
}
print(json.dumps(simple_schema, indent=2, ensure_ascii=False))
print()


# ============================================================
# 示例 5: 带可选参数的例子
# ============================================================

@tool
def search_videos(
    query: str,
    max_results: int = 10,
    duration: Optional[str] = None,
) -> str:
    """搜索视频素材。
    
    Args:
        query: 搜索关键词
        max_results: 最大结果数量，默认为 10
        duration: 视频时长过滤（可选）："short", "medium", "long"
    
    Returns:
        搜索结果的 JSON 字符串
    """
    return json.dumps({"results": []})


print("=" * 80)
print("示例 4: 带可选参数和默认值的转换")
print("=" * 80)

search_schema = {
    "type": "function",
    "function": {
        "name": search_videos.name,
        "description": search_videos.description,
        "parameters": search_videos.parameters,
    }
}
print(json.dumps(search_schema, indent=2, ensure_ascii=False))
print()


# ============================================================
# 示例 6: 展示完整的转换流程
# ============================================================

print("=" * 80)
print("示例 5: 完整的转换流程")
print("=" * 80)

print("""
转换流程：

1. Python 函数定义
   ↓
   @tool 装饰器
   ↓
2. 提取 docstring
   - 使用 inspect.getdoc() 获取原始 docstring
   - 使用 docstring_parser.parse() 解析
   ↓
3. 提取函数签名
   - 使用 inspect.signature() 获取参数
   - 使用 get_type_hints() 获取类型注解
   ↓
4. 生成 JSON Schema
   - 将 Python 类型转换为 JSON Schema 类型
     * str → "string"
     * int → "integer"
     * float → "number"
     * bool → "boolean"
     * list → "array"
     * dict → "object"
     * Optional[T] → 不在 required 列表中
   ↓
5. 组装 Function 对象
   - name: 函数名
   - description: docstring 的前两段
   - parameters: JSON Schema 格式的参数定义
   ↓
6. 发送给 LLM
   - 转换为 OpenAI/Gemini 的 Tool Schema 格式
   - 作为 tools 参数传递给 LLM API
""")


# ============================================================
# 示例 7: 类型转换对照表
# ============================================================

print("=" * 80)
print("示例 6: Python 类型 → JSON Schema 类型对照")
print("=" * 80)

type_mapping = {
    "str": "string",
    "int": "integer",
    "float": "number",
    "bool": "boolean",
    "list": "array",
    "List[str]": "array (items: string)",
    "dict": "object",
    "Dict[str, Any]": "object",
    "Optional[str]": "string (not required)",
    "Literal['a', 'b']": "string (enum: ['a', 'b'])",
}

for py_type, json_type in type_mapping.items():
    print(f"  {py_type:20} → {json_type}")
print()


# ============================================================
# 示例 8: 实际的 LLM API 调用格式
# ============================================================

print("=" * 80)
print("示例 7: 实际发送给 LLM 的完整请求")
print("=" * 80)

llm_request = {
    "model": "gemini-2.5-flash",
    "messages": [
        {
            "role": "system",
            "content": "你是一个AI助手"
        },
        {
            "role": "user",
            "content": "帮我生成一个关于奶酪的规划书"
        }
    ],
    "tools": [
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
                            "description": "文件名（不含扩展名），默认为\"output\""
                        },
                        "file_type": {
                            "type": "string",
                            "description": "文件类型，支持: markdown, python, javascript, typescript, json, yaml, html, css, text"
                        },
                        "system_prompt": {
                            "type": "string",
                            "description": "可选的系统提示词，用于定制LLM的行为"
                        }
                    },
                    "required": ["prompt"]
                }
            }
        }
    ]
}

print(json.dumps(llm_request, indent=2, ensure_ascii=False))
print()

print("=" * 80)
print("总结")
print("=" * 80)
print("""
是的，完全可以做到！

Agno 框架通过以下步骤自动完成转换：

1. @tool 装饰器拦截函数定义
2. 提取 docstring 作为 description
3. 分析函数签名和类型注解
4. 生成符合 JSON Schema 标准的参数定义
5. 创建 Function 对象存储这些信息
6. 在调用 LLM 时，转换为标准的 Tool Schema 格式

这是一个完全自动化的过程，开发者只需要：
- 写好 docstring
- 添加类型注解
- 使用 @tool 装饰器

框架会处理剩下的所有事情！
""")
