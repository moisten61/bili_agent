# Agent 上下文管理详解

## 概述

Agent 的上下文管理是整个系统的核心机制，决定了 Agent 在执行时能"看到"什么信息。Agno 框架提供了一套完整的上下文管理体系，包括历史消息、用户记忆、学习数据、会话状态等多个维度。

---

## 核心概念

### 1. RunContext（运行上下文）

**定义**: 每次 Agent 执行时的运行时上下文对象

```python
@dataclass
class RunContext:
    run_id: str                    # 本次运行的唯一标识
    session_id: str                # 会话标识
    user_id: Optional[str]         # 用户标识
    
    # 工作流相关
    workflow_id: Optional[str]
    workflow_name: Optional[str]
    
    # 上下文数据
    dependencies: Optional[Dict[str, Any]]           # 依赖数据
    knowledge_filters: Optional[...]                 # 知识库过滤器
    metadata: Optional[Dict[str, Any]]               # 元数据
    session_state: Optional[Dict[str, Any]]          # 会话状态
    output_schema: Optional[...]                     # 输出模式
    
    # 运行时解析的对象
    tools: Optional[List[Any]]                       # 工具列表
    knowledge: Optional[Any]                         # 知识库
    members: Optional[List[Any]]                     # 团队成员
```

**传递方式**: 
- 由 Agno 框架自动创建和注入
- Tool 函数通过参数自动接收: `run_context: RunContext = None`

**使用示例**:
```python
@tool
async def my_tool(
    param: str,
    run_context: RunContext = None,
) -> str:
    # 获取会话信息
    session_id = run_context.session_id
    user_id = run_context.user_id
    
    # 获取会话状态
    current_run_id = run_context.session_state.get("current_run_id")
    previous_run_id = run_context.session_state.get("previous_run_id")
    
    # 使用上下文数据
    ...
```

---

## 上下文构建流程

### Agent 执行时的上下文组装


```
用户输入
   ↓
Agent.arun(input, session_id, session_state, ...)
   ↓
1. 创建/获取 Session
   - 从数据库加载或创建新会话
   - 合并 session_state
   ↓
2. 创建 RunContext
   - run_id: 生成唯一标识
   - session_id: 会话标识
   - user_id: 用户标识
   - session_state: 会话状态
   - dependencies, metadata, ...
   ↓
3. 构建 System Message（系统消息）
   ├─ Agent 基础信息
   │  ├─ description（描述）
   │  ├─ role（角色）
   │  ├─ name（名称）
   │  └─ instructions（指令）
   │
   ├─ 上下文信息
   │  ├─ datetime（当前时间）
   │  ├─ location（位置信息）
   │  └─ markdown 格式指示
   │
   ├─ Skills（技能）
   │  └─ skills.get_system_prompt_snippet()
   │
   ├─ Memories（用户记忆）
   │  └─ memory_manager.get_user_memories(user_id)
   │
   ├─ Cultural Knowledge（文化知识）
   │  └─ culture_manager.get_all_knowledge()
   │
   ├─ Session Summary（会话摘要）
   │  └─ session.summary
   │
   ├─ Learnings（学习数据）
   │  └─ learning.build_context(user_id, session_id, agent_id)
   │
   ├─ Knowledge Instructions（知识库指令）
   │  └─ knowledge.build_context()
   │
   └─ Session State（会话状态）
      └─ 如果 add_session_state_to_context=True
   ↓
4. 获取 History Messages（历史消息）
   - 从 session.messages 获取
   - 限制数量: num_history_messages
   - 按时间倒序取最近的消息
   ↓
5. 组装完整消息列表
   [System Message] + [History Messages] + [Current User Message]
   ↓
6. 调用 LLM
   model.generate(messages, tools, ...)
   ↓
7. 处理响应
   - 工具调用 → 执行 Tool → 注入 run_context
   - 流式输出 → 发送事件
   - 更新 session.messages
   ↓
8. 后处理
   - 更新用户记忆（如果 update_memory_on_run=True）
   - 更新学习数据（如果 learning=True）
   - 生成会话摘要（如果 enable_session_summaries=True）
```

---

## 上下文配置参数详解

### 1. 历史消息管理

```python
Agent(
    add_history_to_context=True,      # 是否添加历史消息到上下文
    num_history_messages=20,          # 保留最近 N 条消息
)
```

**工作原理**:
- 从 `session.messages` 中获取历史消息
- 按时间倒序排列，取最近的 `num_history_messages` 条
- 包含用户消息和 Agent 响应
- 自动过滤掉 system 和 tool 角色的消息（在前端展示时）

**数据流**:
```python
# 存储在数据库
session.messages = [
    Message(role="user", content="你好"),
    Message(role="assistant", content="你好！有什么可以帮你的？"),
    Message(role="user", content="帮我生成一个视频规划"),
    ...
]

# 添加到上下文
context_messages = session.messages[-20:]  # 最近 20 条
```

### 2. 用户记忆管理

```python
Agent(
    enable_user_memories=True,        # 启用用户记忆功能
    add_memories_to_context=True,     # 添加记忆到上下文
    update_memory_on_run=True,        # 每次运行后更新记忆
    enable_agentic_memory=False,      # 启用 Agent 主动管理记忆
)
```

**工作原理**:
- 使用 `MemoryManager` 管理用户记忆
- 记忆存储在数据库的 `user_memories` 表
- 每个用户有独立的记忆空间

**记忆数据结构**:
```python
class UserMemory:
    user_id: str
    memory: str              # 记忆内容
    created_at: datetime
    updated_at: datetime
```

**添加到系统消息**:
```
You have access to user info and preferences from previous interactions:

<memories_from_previous_interactions>
- 用户喜欢简洁的视频风格
- 用户的目标受众是年轻人
- 用户偏好使用幽默的语言风格
</memories_from_previous_interactions>

Note: this information is from previous interactions and may be updated 
in this conversation. You should always prefer information from this 
conversation over the past memories.
```

### 3. 学习功能

```python
Agent(
    learning=True,                    # 启用学习功能
    add_learnings_to_context=True,    # 添加学习数据到上下文
)
```

**工作原理**:
- 使用 `LearningMachine` 从交互中学习
- 学习数据存储在 `agent_learnings` 表
- 可以按 user_id, session_id, agent_id 过滤

**学习内容**:
- 用户偏好模式
- 常见任务处理方式
- 成功的交互模式
- 错误和改进点

### 4. 会话状态管理

```python
Agent(
    session_state={"key": "value"},          # 默认会话状态
    add_session_state_to_context=True,       # 添加到上下文
    enable_agentic_state=False,              # Agent 可动态更新状态
    overwrite_db_session_state=False,        # 是否覆盖数据库状态
)
```

**工作原理**:
- `session_state` 是一个字典，存储会话级别的状态数据
- 持久化到数据库的 `session_state` 字段
- 可以在运行时传递和更新

**本项目使用示例**:
```python
# runtime/run_manager.py
async for run_output_event in agent.arun(
    input=prompt,
    session_id=session_id,
    session_state={
        "current_run_id": run_id,
        "previous_run_id": previous_run_id,
    },
):
    ...

# 在 Tool 中访问
@tool
async def my_tool(run_context: RunContext = None):
    current_run_id = run_context.session_state["current_run_id"]
    previous_run_id = run_context.session_state["previous_run_id"]
```

**状态合并策略**:
```python
if overwrite_db_session_state:
    # 完全覆盖数据库中的状态
    final_state = provided_session_state
else:
    # 合并：数据库状态 + 提供的状态
    final_state = {**db_session_state, **provided_session_state}
```

### 5. 会话摘要

```python
Agent(
    enable_session_summaries=True,           # 启用会话摘要
    add_session_summary_to_context=True,     # 添加摘要到上下文
)
```

**工作原理**:
- 在每次运行结束时生成会话摘要
- 摘要包含关键信息和上下文
- 用于长对话的上下文压缩

**添加到系统消息**:
```
Here is a brief summary of your previous interactions:

<summary_of_previous_interactions>
用户正在创建一个关于奶酪的视频。已经完成了规划阶段，
生成了包含 5 个场景的创作规划书。当前正在执行视频制作阶段。
</summary_of_previous_interactions>

Note: this information is from previous interactions and may be outdated.
You should ALWAYS prefer information from this conversation over the past summary.
```

### 6. 会话缓存

```python
Agent(
    cache_session=True,               # 缓存会话以提高性能
)
```

**工作原理**:
- 将 session 对象缓存在内存中
- 避免每次都从数据库加载
- 提高响应速度

---

## 上下文变量解析

### 变量替换机制

Agent 支持在消息中使用变量，这些变量会在运行时被替换：

```python
# 定义带变量的消息
instructions = "你好 {user_id}，当前任务是 {task_name}"

# 运行时提供变量
agent.run(
    input="...",
    session_state={"task_name": "视频制作"},
    metadata={"user_id": "user_123"},
)

# 最终消息
# "你好 user_id, 当前任务是视频制作"
```

**变量来源优先级**:
```python
format_variables = ChainMap(
    session_state,      # 最高优先级
    dependencies,
    metadata,
    {"user_id": user_id},
)
```

**安全替换**:
- 使用 `string.Template.safe_substitute()`
- 未找到的变量保持原样
- 避免注入攻击

---

## 本项目的上下文管理实践

### 1. Agent 配置

```python
# agent/agent.py
def new_agent() -> Agent:
    return Agent(
        instructions=SYSTEM_PROMPT,
        model=get_model("peanut"),
        db=session_db,
        
        # ========== 历史管理 ==========
        add_history_to_context=True,
        num_history_messages=20,        # 保留最近 20 条消息
        cache_session=True,
        
        # ========== 记忆管理 ==========
        enable_user_memories=True,
        add_memories_to_context=True,
        update_memory_on_run=True,
        
        # ========== 学习功能 ==========
        learning=True,
        add_learnings_to_context=True,
    )
```

### 2. 运行时上下文传递

```python
# runtime/run_manager.py
async for run_output_event in agent.arun(
    input=prompt,
    stream=True,
    stream_events=True,
    run_id=run_id,
    session_id=session_id,
    session_state={
        "current_run_id": run_id,
        "previous_run_id": previous_run_id,
    },
):
    await self._handle_agent_event(run_output_event, run_id, session_id)
```

### 3. Tool 中使用上下文

```python
# agent/tools/document.py
@tool
async def llm_write_file(
    prompt: str,
    filename: str = "output",
    file_type: str = "markdown",
    system_prompt: str = "",
    run_context: RunContext = None,  # 自动注入
) -> str:
    # 获取 session_id
    session_id = run_context.session_id if run_context else ""
    
    # 使用 session_id 管理文件状态
    state = get_file_state(session_id)
    ...
```

```python
# agent/tools/video_clips.py
@tool
async def manage_video_clips(
    action: Literal["create", "update", "delete", "get", "replace"],
    clips: Optional[List[dict]] = None,
    clip_id: Optional[int] = None,
    run_context: RunContext = None,
) -> str:
    # 验证上下文
    if not run_context or not run_context.session_id:
        return json.dumps({
            "success": False,
            "error": "session_id is required from run_context"
        })
    
    session_id = run_context.session_id
    
    # 使用 session_id 查询数据
    clips_data = await video_clips_table.fetch_clips_by_session(
        conn, session_id
    )
    ...
```

### 4. 事件队列中使用上下文

```python
# runtime/event.py
class EventEmitter:
    async def emit(
        self,
        event_type: str,
        run_context: RunContext,
        *,
        is_finish: bool = False,
        payload: Optional[Dict[str, Any]] = None,
    ) -> int:
        return await record_runtime_event(
            run_id=run_context.session_state["current_run_id"],
            session_id=run_context.session_id,
            event_type=event_type,
            is_finish=is_finish,
            payload=payload,
        )
```

---

## 上下文大小管理

### 问题：上下文窗口限制

LLM 有最大上下文窗口限制（如 Gemini 2.5 Flash: 1M tokens），需要合理管理上下文大小。

### 策略 1: 限制历史消息数量

```python
num_history_messages=20  # 只保留最近 20 条
```

### 策略 2: 会话摘要

```python
enable_session_summaries=True
```

长对话会被压缩成摘要，减少 token 使用。

### 策略 3: 上下文压缩

```python
Agent(
    compression_manager=CompressionManager(
        strategy="summarize",  # 或 "truncate"
        max_tokens=100000,
    )
)
```

### 策略 4: 选择性添加

根据任务需要，选择性启用上下文组件：

```python
# 简单任务：最小上下文
Agent(
    add_history_to_context=False,
    add_memories_to_context=False,
    add_learnings_to_context=False,
)

# 复杂任务：完整上下文
Agent(
    add_history_to_context=True,
    add_memories_to_context=True,
    add_learnings_to_context=True,
    add_session_summary_to_context=True,
)
```

---

## 上下文调试

### 1. 查看完整上下文

```python
Agent(
    debug_mode=True,  # 启用调试模式
)
```

会打印完整的系统消息和上下文信息。

### 2. 检查数据库

```sql
-- 查看会话消息
SELECT * FROM agent_sessions WHERE session_id = 'xxx';

-- 查看用户记忆
SELECT * FROM user_memories WHERE user_id = 'xxx';

-- 查看学习数据
SELECT * FROM agent_learnings WHERE agent_id = 'xxx';

-- 查看事件
SELECT * FROM script_events WHERE run_id = 'xxx' ORDER BY event_id;
```

### 3. 日志追踪

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

会输出详细的上下文构建过程。

---

## 最佳实践

### 1. 合理设置历史消息数量

```python
# 短对话任务
num_history_messages=5

# 中等对话任务
num_history_messages=20

# 长对话任务
num_history_messages=50
enable_session_summaries=True  # 配合摘要使用
```

### 2. 使用会话状态传递关键信息

```python
# 传递任务上下文
session_state={
    "current_run_id": run_id,
    "previous_run_id": previous_run_id,
    "task_type": "video_creation",
    "project_id": "proj_123",
}
```

### 3. 在 Tool 中验证上下文

```python
@tool
async def my_tool(run_context: RunContext = None):
    if not run_context or not run_context.session_id:
        raise ValueError("RunContext is required")
    
    # 安全使用
    session_id = run_context.session_id
```

### 4. 利用记忆功能个性化体验

```python
# 启用记忆
enable_user_memories=True
update_memory_on_run=True

# Agent 会自动记住：
# - 用户偏好
# - 常用设置
# - 历史选择
```

### 5. 使用学习功能持续改进

```python
learning=True
add_learnings_to_context=True

# Agent 会学习：
# - 成功的交互模式
# - 用户反馈
# - 错误和改进
```

---

## 总结

Agent 的上下文管理是一个多层次、多维度的系统：

1. **RunContext**: 运行时上下文对象，贯穿整个执行流程
2. **System Message**: 包含 Agent 身份、指令、技能、记忆等
3. **History Messages**: 对话历史，提供连续性
4. **Session State**: 会话状态，传递任务相关数据
5. **Memories & Learnings**: 长期记忆和学习数据
6. **Tool Context**: 工具执行时的上下文注入

通过合理配置这些组件，可以让 Agent 具备：
- **连续性**: 记住对话历史
- **个性化**: 记住用户偏好
- **智能化**: 从交互中学习
- **灵活性**: 适应不同任务场景
