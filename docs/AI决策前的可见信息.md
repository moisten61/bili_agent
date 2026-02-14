# AI 决策前的可见信息详解

本文档详细说明 LLM 在选择 Skills 和 Tools 之前能够看到的所有信息，以及这些信息是如何组装和呈现的。

---

## 核心问题

**Q: AI 在决策前能看到什么？**

A: AI 在每次调用时会收到一个完整的 `messages` 数组，包含：
1. **System Message**（系统消息）- 包含身份、指令、Skills 元数据、Tools 定义等
2. **History Messages**（历史消息）- 之前的对话记录
3. **Current User Message**（当前用户消息）- 本次用户输入

同时，LLM 还会收到：
4. **Tools Schema**（工具模式）- 可调用的工具列表及其参数定义

---

## 信息组装的完整流程

### 阶段 1: Agent 初始化时

```python
# agent/agent.py
def new_agent() -> Agent:
    return Agent(
        instructions=SYSTEM_PROMPT,  # 从 SYSTEM.md 读取
        model=get_model("peanut"),
        
        # 加载 Skills
        skills=Skills(
            loaders=[
                LocalSkills("agent/skills/basic"),
                LocalSkills("agent/skills/extends"),
            ]
        ),
        
        # 注册 Tools
        tools=[
            llm_write_file,
            http_request,
            manage_video_clips,
        ],
    )
```

**此时发生**:
1. Skills 从文件系统加载
2. 每个 Skill 的 SKILL.md 被解析
3. Tools 被注册到 Agent

---

### 阶段 2: 用户发起请求时

```python
# runtime/run_manager.py
async for run_output_event in agent.arun(
    input=prompt,
    stream=True,
    session_id=session_id,
    session_state={...},
):
    ...
```

**此时发生**:
1. 创建 RunContext
2. 加载/创建 Session
3. 构建 System Message
4. 获取 History Messages
5. 组装完整的 messages 数组
6. 准备 Tools Schema
7. 调用 LLM

---

## System Message 的详细构成

### 1. 基础身份和指令

```python
# 来源: agent/agent.py 的 instructions 参数
# 文件: agent/skills/SYSTEM.md

system_message_content = """
你是一个专业的AI视频创作助手，帮助用户完成视频制作的全流程。

## 核心工作模式

你通过调用 **技能（Skills）** 来完成任务。每个技能会告诉你具体如何操作，你只需要：

1. 理解用户需求
2. 选择合适的技能
3. 按技能说明执行

## 工作流程

### 第一步：需求分析

收到用户输入后，调用 `brainstorming` 技能分析需求，它会告诉你下一步该做什么。

[... 完整的 SYSTEM.md 内容 ...]
"""
```

### 2. 附加信息

```python
# 由 Agent 配置自动添加
<additional_information>
- Use markdown to format your answers.
- The current time is 2026-02-14 15:30:00+08:00.
- Your name is: peanut-agent.
</additional_information>
```

### 3. Skills 元数据（关键！）

```python
# 由 skills.get_system_prompt_snippet() 生成
# 来源: .venv/.../agno/skills/agent_skills.py

<skills_system>

## What are Skills?
Skills are packages of domain expertise that extend your capabilities. Each skill contains:
- **Instructions**: Detailed guidance on when and how to apply the skill
- **Scripts**: Executable code templates you can use or adapt
- **References**: Supporting documentation (guides, cheatsheets, examples)

## IMPORTANT: How to Use Skills
**Skill names are NOT callable functions.** You cannot call a skill directly by its name.
Instead, you MUST use the provided skill access tools:

1. `get_skill_instructions(skill_name)` - Load the full instructions for a skill
2. `get_skill_reference(skill_name, reference_path)` - Access specific documentation
3. `get_skill_script(skill_name, script_path, execute=False)` - Read or run scripts

## Progressive Discovery Workflow
1. **Browse**: Review the skill summaries below to understand what's available
2. **Load**: When a task matches a skill, call `get_skill_instructions(skill_name)` first
3. **Reference**: Use `get_skill_reference` to access specific documentation as needed
4. **Scripts**: Use `get_skill_script` to read or execute scripts from a skill

**IMPORTANT**: References are documentation files (NOT executable). Only use `get_skill_script` when `<scripts>` lists actual script files. If `<scripts>none</scripts>`, do NOT call `get_skill_script`.

This approach ensures you only load detailed instructions when actually needed.

## Available Skills
<skill>
  <name>brainstorming</name>
  <description>在进行任何视频处理相关工作前必须使用，包括生成视频或修改视频行为。在实施前探索用户意图、需求和设计。</description>
  <scripts>none</scripts>
</skill>
<skill>
  <name>plan</name>
  <description>生成视频创作规划书</description>
  <scripts>none</scripts>
</skill>
<skill>
  <name>todo</name>
  <description>生成任务清单</description>
  <scripts>none</scripts>
</skill>
<skill>
  <name>audio-generate</name>
  <description>生成音频</description>
  <scripts>none</scripts>
</skill>
<skill>
  <name>image-generate</name>
  <description>生成图片</description>
  <scripts>none</scripts>
</skill>
<skill>
  <name>video-material-search</name>
  <description>搜索视频素材</description>
  <scripts>none</scripts>
</skill>

</skills_system>
```

**关键点**:
- AI 只能看到 Skill 的 **name** 和 **description**
- AI **看不到** Skill 的完整 instructions（详细指令）
- AI 需要通过调用 `get_skill_instructions(skill_name)` 才能获取完整指令

### 4. 用户记忆（如果有）

```python
# 由 memory_manager.get_user_memories(user_id) 生成

You have access to user info and preferences from previous interactions that you can use to personalize your response:

<memories_from_previous_interactions>
- 用户想做一个关于奶酪的搞笑视频
- 用户喜欢夸张搞怪的风格
- 视频主题：被朋友教唆买奶酪的故事
</memories_from_previous_interactions>

Note: this information is from previous interactions and may be updated in this conversation. You should always prefer information from this conversation over the past memories.
```

### 5. 学习数据（如果有）

```python
# 由 learning.build_context() 生成

<learnings>
- 用户倾向于快速推进项目，不喜欢过多的确认环节
- 用户对搞笑内容的接受度高
- 用户喜欢按步骤执行任务
</learnings>
```

### 6. 会话状态（如果启用）

```python
# 如果 add_session_state_to_context=True

<session_state>
{
    "current_run_id": "run_005",
    "previous_run_id": "run_004",
    "project_status": "execution",
    "completed_tasks": ["planning", "todo_list"]
}
</session_state>
```

---

## Tools Schema 的呈现

### Tools 如何呈现给 LLM

LLM 除了收到 System Message，还会收到一个 `tools` 参数，包含所有可调用的工具：

```python
tools = [
    # ========== Skills 访问工具（自动生成）==========
    {
        "type": "function",
        "function": {
            "name": "get_skill_instructions",
            "description": "Load the full instructions for a skill. Use this when you need to follow a skill's guidance.",
            "parameters": {
                "type": "object",
                "properties": {
                    "skill_name": {
                        "type": "string",
                        "description": "The name of the skill to get instructions for"
                    }
                },
                "required": ["skill_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_skill_reference",
            "description": "Load a reference document from a skill's references. Use this to access detailed documentation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "skill_name": {"type": "string"},
                    "reference_path": {"type": "string"}
                },
                "required": ["skill_name", "reference_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_skill_script",
            "description": "Read or execute a script from a skill. Set execute=True to run the script and get output, or execute=False (default) to read the script content.",
            "parameters": {
                "type": "object",
                "properties": {
                    "skill_name": {"type": "string"},
                    "script_path": {"type": "string"},
                    "execute": {"type": "boolean", "default": False},
                    "args": {"type": "array", "items": {"type": "string"}},
                    "timeout": {"type": "integer", "default": 30}
                },
                "required": ["skill_name", "script_path"]
            }
        }
    },
    
    # ========== 业务工具（手动注册）==========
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
    },
    {
        "type": "function",
        "function": {
            "name": "http_request",
            "description": "通用 HTTP 请求工具\n\n用于调用外部 API 服务，由 skill 指定具体的端点和参数。",
            "parameters": {
                "type": "object",
                "properties": {
                    "endpoint": {"type": "string"},
                    "method": {"type": "string", "default": "POST"},
                    "data": {"type": "object"},
                    "params": {"type": "object"},
                    "headers": {"type": "object"},
                    "base_url": {"type": "string"}
                },
                "required": ["endpoint"]
            }
        }
    },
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
                        "description": "操作类型"
                    },
                    "clips": {
                        "type": "array",
                        "items": {"type": "object"},
                        "description": "视频分镜数据列表"
                    },
                    "clip_id": {
                        "type": "integer",
                        "description": "视频分镜ID，用于update和delete操作"
                    }
                },
                "required": ["action"]
            }
        }
    }
]
```

---

## AI 的决策流程

### 第一步：接收完整上下文

```python
# LLM 接收到的完整请求
request = {
    "model": "gemini-2.5-flash",
    "messages": [
        {"role": "system", "content": "完整的系统消息..."},
        {"role": "user", "content": "历史消息1"},
        {"role": "assistant", "content": "历史响应1"},
        {"role": "user", "content": "当前用户输入"}
    ],
    "tools": [
        # 所有可用工具的 schema
    ],
    "stream": True
}
```

### 第二步：AI 分析和决策

AI 会基于以下信息做决策：

1. **System Message 中的指令**
   - "收到用户输入后，调用 `brainstorming` 技能分析需求"
   - "技能优先：通过技能完成任务"

2. **Skills 元数据**
   - 看到 `brainstorming` 的 description
   - 知道需要调用 `get_skill_instructions("brainstorming")` 获取详细指令

3. **历史对话**
   - 了解之前的交互
   - 知道当前处于哪个阶段

4. **用户记忆和学习数据**
   - 个性化决策
   - 避免重复询问

5. **可用工具列表**
   - 知道有哪些工具可以调用
   - 了解每个工具的参数

### 第三步：AI 的典型决策路径

```
用户输入: "我想做一个关于奶酪的视频"
   ↓
AI 思考:
1. System Message 说：收到用户输入后，调用 brainstorming 技能
2. Skills 列表中有 brainstorming，description 是"在进行任何视频处理相关工作前必须使用"
3. 但我只看到 name 和 description，没有详细指令
4. 需要调用 get_skill_instructions("brainstorming") 获取完整指令
   ↓
AI 决策: 调用 get_skill_instructions
   ↓
Tool 返回:
{
    "skill_name": "brainstorming",
    "description": "...",
    "instructions": "# 视频处理任务的头脑风暴\n\n## 概述\n\n通过自然的对话...",
    "available_scripts": [],
    "available_references": []
}
   ↓
AI 再次思考:
1. 现在我有了完整的 brainstorming 指令
2. 指令说：逐个提问来细化想法，一次一个问题
3. 指令说：尽可能使用选择题
4. 指令说：重点理解视频摄像
   ↓
AI 生成响应:
"好的！让我们一起来规划这个关于奶酪的视频。

首先，我想了解一下：

**这个视频的主要目的是什么？**

A. 教育科普...
B. 娱乐搞笑...
C. 产品推广...
D. 美食分享...

请选择最符合你想法的选项，或者告诉我其他的目的。"
```

---

## Skills 的渐进式加载机制

### 为什么不一次性加载所有 Skill 指令？

**原因**:
1. **上下文窗口限制**: 所有 Skills 的完整指令可能有数万 tokens
2. **相关性**: 大部分 Skills 在当前任务中不需要
3. **效率**: 只加载需要的 Skills，减少 token 消耗

### 渐进式加载流程

```
阶段 1: 初始化
├─ 加载所有 Skills 的元数据（name + description）
└─ 添加到 System Message（约 500 tokens）

阶段 2: 需要时加载
├─ AI 决定需要某个 Skill
├─ 调用 get_skill_instructions(skill_name)
└─ 获取完整的 instructions（约 1000-3000 tokens）

阶段 3: 按需访问
├─ 如果需要参考文档
├─ 调用 get_skill_reference(skill_name, reference_path)
└─ 获取特定文档内容
```

### 实际示例

```python
# 第一轮：AI 只看到元数据
<skill>
  <name>brainstorming</name>
  <description>在进行任何视频处理相关工作前必须使用</description>
  <scripts>none</scripts>
</skill>

# AI 决定需要这个 Skill，调用工具
get_skill_instructions("brainstorming")

# 第二轮：AI 收到完整指令
{
    "skill_name": "brainstorming",
    "instructions": """
# 视频处理任务的头脑风暴

## 概述
通过自然的对话，将视频处理想法转化为完整的设计思路。

## 流程
**理解想法：**
- 首先查看当前项目状态
- 逐个提问来细化想法
- 尽可能使用选择题
...
"""
}

# 现在 AI 有了完整的指导，可以按指令执行
```

---

## Tools 的直接可见性

与 Skills 不同，Tools 的完整定义在第一次调用时就对 AI 可见：

```python
# AI 从一开始就能看到 llm_write_file 的完整定义
{
    "name": "llm_write_file",
    "description": "使用LLM流式生成文件内容...",
    "parameters": {
        "prompt": "生成文件内容的提示词...",
        "filename": "文件名...",
        "file_type": "文件类型...",
        "system_prompt": "可选的系统提示词..."
    }
}
```

**为什么 Tools 可以直接可见？**
1. Tools 的定义通常较短（几百 tokens）
2. Tools 是具体的执行能力，需要明确的参数定义
3. Tools 数量相对较少（本项目只有 6 个）

---

## 完整的信息层次

```
┌─────────────────────────────────────────────────────────┐
│                   LLM 第一次调用                         │
├─────────────────────────────────────────────────────────┤
│ System Message:                                         │
│  ├─ 基础指令（SYSTEM.md）                 ~2000 tokens  │
│  ├─ Skills 元数据（name + description）   ~500 tokens   │
│  ├─ 用户记忆                              ~200 tokens   │
│  ├─ 学习数据                              ~200 tokens   │
│  └─ 会话状态                              ~100 tokens   │
│                                                          │
│ History Messages:                         ~1000 tokens   │
│                                                          │
│ Current User Message:                     ~50 tokens     │
│                                                          │
│ Tools Schema:                             ~1000 tokens   │
│  ├─ get_skill_instructions                              │
│  ├─ get_skill_reference                                 │
│  ├─ get_skill_script                                    │
│  ├─ llm_write_file                                      │
│  ├─ http_request                                        │
│  └─ manage_video_clips                                  │
│                                                          │
│ 总计: ~5000 tokens                                       │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│              LLM 调用 get_skill_instructions 后          │
├─────────────────────────────────────────────────────────┤
│ 上述所有内容 +                                           │
│                                                          │
│ Tool Response:                            ~2000 tokens   │
│  └─ brainstorming 的完整 instructions                   │
│                                                          │
│ 总计: ~7000 tokens                                       │
└─────────────────────────────────────────────────────────┘
```

---

## 关键要点总结

### AI 在决策前能看到：

1. **完整的 System Message**
   - 身份和基础指令
   - Skills 的 name 和 description（不是完整指令）
   - 用户记忆和学习数据
   - 会话状态

2. **历史对话记录**
   - 最近 N 条消息（num_history_messages）
   - 包含之前的 Tool 调用结果

3. **所有可用 Tools 的完整定义**
   - Skills 访问工具（get_skill_instructions 等）
   - 业务工具（llm_write_file 等）

### AI 看不到（需要主动获取）：

1. **Skills 的完整 instructions**
   - 需要调用 `get_skill_instructions(skill_name)`

2. **Skills 的 references 内容**
   - 需要调用 `get_skill_reference(skill_name, reference_path)`

3. **Skills 的 scripts 内容**
   - 需要调用 `get_skill_script(skill_name, script_path)`

### 设计优势：

1. **节省 tokens**: 只加载需要的 Skills
2. **提高效率**: 减少无关信息干扰
3. **灵活扩展**: 可以添加更多 Skills 而不影响初始上下文大小
4. **按需加载**: AI 根据任务需要动态获取详细指令
