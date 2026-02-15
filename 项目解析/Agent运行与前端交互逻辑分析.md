# Agent运行与前端交互逻辑分析

## 目录
1. [整体架构概览](#整体架构概览)
2. [核心交互流程](#核心交互流程)
3. [关键组件详解](#关键组件详解)
4. [事件系统](#事件系统)
5. [数据流向](#数据流向)
6. [完整交互时序图](#完整交互时序图)

---

## 1. 整体架构概览

### 1.1 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                         前端 (React)                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌────────────────────────────────────────────────────────┐    │
│  │  ChatPage 组件                                          │    │
│  │  - 消息列表管理                                         │    │
│  │  - 文件状态管理                                         │    │
│  │  - Todo状态管理                                         │    │
│  │  - 视频分镜管理                                         │    │
│  └────────────────────────────────────────────────────────┘    │
│                          ↓                                       │
│  ┌────────────────────────────────────────────────────────┐    │
│  │  API Service (api.ts)                                   │    │
│  │  - chatAPI.sendMessage()                                │    │
│  │  - 流式响应处理                                         │    │
│  │  - 事件解析和分发                                       │    │
│  └────────────────────────────────────────────────────────┘    │
│                                                                  │
└──────────────────────────────┬───────────────────────────────────┘
                               │ HTTP/SSE
                               ↓
┌─────────────────────────────────────────────────────────────────┐
│                      后端 (FastAPI + Agno)                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌────────────────────────────────────────────────────────┐    │
│  │  main.py - FastAPI应用                                  │    │
│  │  - POST /agents/peanut-agent/runs                       │    │
│  │  - 路由处理和响应流                                     │    │
│  └────────────────────────────────────────────────────────┘    │
│                          ↓                                       │
│  ┌────────────────────────────────────────────────────────┐    │
│  │  RunManager (runtime/run_manager.py)                    │    │
│  │  - create_run(): 创建运行                               │    │
│  │  - _execute_run(): 执行Agent                            │    │
│  │  - _handle_agent_event(): 处理事件                      │    │
│  └────────────────────────────────────────────────────────┘    │
│                          ↓                                       │
│  ┌────────────────────────────────────────────────────────┐    │
│  │  Agent (agent/agent.py)                                 │    │
│  │  - new_agent(): 创建Agent实例                           │    │
│  │  - agent.arun(): 异步运行                               │    │
│  │  - Skills + Tools                                       │    │
│  └────────────────────────────────────────────────────────┘    │
│                          ↓                                       │
│  ┌────────────────────────────────────────────────────────┐    │
│  │  Event System (runtime/event.py)                        │    │
│  │  - record_runtime_event(): 记录事件                     │    │
│  │  - 事件持久化到SQLite                                   │    │
│  └────────────────────────────────────────────────────────┘    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. 核心交互流程

### 2.1 用户发送消息的完整流程

```
用户输入消息
    ↓
前端: ChatPage.handleSend()
    ↓
前端: chatAPI.sendMessage()
    ↓
HTTP POST: /agents/peanut-agent/runs
    ↓
后端: AgentOS路由处理
    ↓
后端: RunManager.create_run()
    ├─ 生成 run_id 和 session_id
    ├─ 保存到数据库
    └─ 创建异步任务
    ↓
后端: RunManager._execute_run()
    ├─ 初始化 PlanDB
    ├─ 复制前一个运行的场景（如果有）
    └─ 调用 agent.arun()
    ↓
后端: Agent执行
    ├─ 调用Skills（brainstorming, plan, todo等）
    ├─ 调用Tools（llm_write_file, manage_video_clips等）
    └─ 生成事件流
    ↓
后端: RunManager._handle_agent_event()
    └─ 调用 record_runtime_event() 持久化事件
    ↓
后端: 通过SSE流式返回事件
    ↓
前端: chatAPI.sendMessage() 接收流
    ├─ 解析SSE事件
    ├─ 处理不同事件类型
    │   ├─ RunContent: 文本内容
    │   ├─ ToolCallStarted: 工具开始
    │   ├─ ToolCallCompleted: 工具完成
    │   └─ session_id: 会话ID
    └─ 调用回调函数更新UI
    ↓
前端: 更新UI状态
    ├─ 添加消息到列表
    ├─ 更新文件状态
    ├─ 更新Todo列表
    └─ 刷新视频分镜
```

### 2.2 关键步骤详解

#### Step 1: 前端发送消息

```typescript
// web/src/services/api.ts
const response = await fetch(`${API_BASE_URL}/agents/peanut-agent/runs`, {
  method: 'POST',
  body: formData,  // 包含 message 和 session_id
});
```

#### Step 2: 后端创建运行

```python
# runtime/run_manager.py
async def create_run(self, *, prompt: str, session_id: str, ...):
    run_id = uuid.uuid4().hex
    # 保存到数据库
    await self.storage.save_run(session_id, run_id, previous_run_id)
    # 创建异步任务
    task = asyncio.create_task(self._execute_run(...))
    return run_id
```

#### Step 3: Agent执行

```python
# runtime/run_manager.py
async def _execute_run(self, *, run_id: str, prompt: str, ...):
    agent = new_agent(session_id=session_id, run_id=run_id, db=plan_db)

    async for run_output_event in agent.arun(
        input=prompt,
        stream=True,
        stream_events=True,
        run_id=run_id,
        session_id=session_id,
    ):
        await self._handle_agent_event(run_output_event, run_id, session_id)
```

#### Step 4: 事件持久化

```python
# runtime/run_manager.py
async def _handle_agent_event(self, run_output_event, run_id, session_id):
    payload = self._serialize_event(run_output_event)
    event_type = payload.get("event") or "runtime_agent.stream.output"

    await record_runtime_event(
        run_id=run_id,
        session_id=session_id,
        event_type=event_type,
        payload=payload,
    )
```

#### Step 5: 前端接收和处理事件

```typescript
// web/src/services/api.ts
const lines = chunk.split('\n');
for (const line of lines) {
  if (line.startsWith('data: ')) {
    const parsed = JSON.parse(data);

    // 处理不同事件类型
    if (parsed.event === 'RunContent') {
      onChunk(parsed.content);  // 文本内容
    }
    if (parsed.event === 'ToolCallStarted') {
      // 工具开始执行
      if (toolName === 'llm_write_file') {
        onFileEvent({ type: 'file_start', ... });
      }
    }
    if (parsed.event === 'ToolCallCompleted') {
      // 工具执行完成
      if (toolName === 'manage_video_clips') {
        onVideoClipsUpdate();  // 刷新视频分镜
      }
    }
  }
}
```

---

## 3. 关键组件详解

### 3.1 RunManager (运行管理器)

**职责**: 协调Agent执行、事件持久化和状态追踪

**核心方法**:

```python
class RunManager:
    async def create_run(self, *, prompt, session_id, ...):
        """创建新的运行，生成run_id，启动异步任务"""

    async def _execute_run(self, *, run_id, prompt, ...):
        """执行Agent运行，处理事件流"""

    async def _handle_agent_event(self, run_output_event, run_id, session_id):
        """处理单个Agent事件，序列化并持久化"""

    async def cancel_run(self, run_id):
        """取��正在运行的任务"""

    async def get_events(self, run_id, after=None):
        """获取运行的事件列表（用于轮询）"""
```

**关键特性**:
- 异步任务管理: 使用 `asyncio.create_task` 在后台运行Agent
- 状态追踪: 维护 `_status` 字典记录运行状态
- 事件持久化: 所有事件都存储到SQLite的 `script_events` 表
- 场景复制: 支持从前一个运行复制场景到新运行

### 3.2 Agent (AI代理)

**职责**: 执行AI任务，调用Skills和Tools

**配置** (agent/agent.py):

```python
def new_agent() -> Agent:
    return Agent(
        name="peanut-agent",
        model=get_model("peanut"),  # Gemini 2.5 Flash
        db=session_db,  # SQLite会话存储
        skills=Skills(
            loaders=[
                LocalSkills("agent/skills/basic"),    # 基础技能
                LocalSkills("agent/skills/extends"),  # 执行技能
            ]
        ),
        tools=[
            llm_write_file,        # LLM文件写入
            http_request,          # HTTP请求
            manage_video_clips,    # 视频分镜管理
        ],
        add_history_to_context=True,
        num_history_messages=20,
        enable_user_memories=True,
        learning=True,
    )
```

**Skills**:
- `brainstorming`: 需求分析
- `plan`: 生成创作规划书
- `todo`: 生成任务清单
- `image-generate`: 图像生成
- `audio-generate`: 音频生成
- `video-material-search`: 视频素材搜索

**Tools**:
- `llm_write_file`: 使用独立LLM流式生成文件
- `http_request`: 调用外部API
- `manage_video_clips`: CRUD操作视频分镜

### 3.3 llm_write_file Tool (文件生成工具)

**职责**: 使用独立LLM流式生成文件内容

**工作流程**:

```python
@tool
async def llm_write_file(prompt, filename, file_type, run_context):
    # 1. 获取session_id
    session_id = run_context.session_id

    # 2. 发送开始事件
    await emit_file_event(session_id, "file_start", {...})

    # 3. 调用LLM流式生成
    agent = Agent(model=get_model("peanut"))
    async for e in agent.arun(input=messages, stream=True):
        if e.event == "RunContent":
            # 4. 发送内容块事件
            await emit_file_event(session_id, "file_chunk", {
                "chunk": content_chunk,
                "full_content": state["content"]
            })

    # 5. 保存文件
    file_path = FILES_OUTPUT_DIR / full_filename
    with open(file_path, "w") as f:
        f.write(state["content"])

    # 6. 发送完成事件
    await emit_file_event(session_id, "file_finish", {
        "file_url": f"/output/docs/{full_filename}",
        ...
    })

    # 7. 返回结果给Agent
    return json.dumps({"success": True, "file_url": file_url, ...})
```

**事件流**:
```
file_start → file_chunk (多次) → file_finish
```

**注意**: 这个工具的事件是通过内部的 `emit_file_event` 发送的，不是通过 `record_runtime_event`。前端通过解析 `ToolCallCompleted` 事件中的 `tool.result` 来获取文件信息。


### 3.4 前端 ChatPage 组件

**职责**: 管理聊天界面、消息列表、文件状态、Todo列表和视频分镜

**核心状态**:

```typescript
const [messages, setMessages] = useState<Message[]>([]);
const [fileState, setFileState] = useState<FileState>({...});
const [todoData, setTodoData] = useState<TodoData | null>(null);
const [videoClips, setVideoClips] = useState<VideoClip[]>([]);
const [isLoading, setIsLoading] = useState(false);
```

**核心方法**:

```typescript
const handleSend = async (message: string) => {
  // 1. 添加用户消息
  const userMessage = { role: 'user', content: message, ... };
  setMessages(prev => [...prev, userMessage]);

  // 2. 调用API发送消息
  const response = await chatAPI.sendMessage(
    message,
    onChunk,              // 处理文本块
    onPlan,               // 处理规划
    onFileEvent,          // 处理文件事件
    onSessionId,          // 处理session_id
    onVideoClipsUpdate,   // 处理视频分镜更新
  );

  // 3. 添加Agent响应消息
  const agentMessage = { role: 'agent', content: response.message, ... };
  setMessages(prev => [...prev, agentMessage]);
};
```

**事件处理回调**:

```typescript
// 文本内容流式更新
const onChunk = (chunk: string) => {
  setCurrentAgentMessage(prev => prev + chunk);
};

// 文件事件处理
const onFileEvent = (event: FileEvent) => {
  if (event.type === 'file_start') {
    setFileState({ isWriting: true, filename: event.data.filename, ... });
  }
  if (event.type === 'file_chunk') {
    setFileState(prev => ({ ...prev, content: event.data.full_content }));
  }
  if (event.type === 'file_finish') {
    setFileState(prev => ({ ...prev, isWriting: false, fileUrl: event.data.file_url }));
    // 添加文件卡片消息
    const fileMessage = { type: 'file', fileData: {...}, ... };
    setMessages(prev => [...prev, fileMessage]);
  }
};

// 视频分镜更新
const onVideoClipsUpdate = async () => {
  const clips = await videoClipsAPI.getClips(sessionId);
  setVideoClips(clips);
};
```

---

## 4. 事件系统

### 4.1 事件类型

**定义** (runtime/event.py):

```python
class EventType:
    RUNTIME_SCENE_PROGRESS_UPDATED = "runtime_scene.progress.updated"
    RUNTIME_AGENT_STREAM_OUTPUT = "runtime_agent.stream.output"
    WORKFLOW_PLAN_CREATE_COMPLETED = "workflow_plan.create.completed"
    ALL_AGENT_RUN_COMPLETED = "all_agents.run.completed"
```

**Agno框架事件**:
- `RunContent`: Agent生成的文本内容
- `ToolCallStarted`: 工具开始执行
- `ToolCallCompleted`: 工具执行完成
- `RunResponse`: 运行响应

### 4.2 事件持久化

**存储位置**: SQLite数据库的 `script_events` 表

**表结构**:
```sql
CREATE TABLE script_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload TEXT,  -- JSON格式
    is_finish BOOLEAN DEFAULT 0,
    created_at REAL
);
```

**持久化函数**:

```python
async def record_runtime_event(
    *,
    run_id: str,
    event_type: str,
    session_id: Optional[str] = None,
    is_finish: bool = False,
    payload: Optional[Dict[str, Any]] = None,
) -> int:
    """将事件持久化到SQLite"""
    record = {"ts": datetime.now().timestamp(), ...}
    if payload:
        record.update(payload)
    return await asyncio.to_thread(
        store_script_event,
        run_id=run_id,
        payload=record,
        event_type=event_type,
        is_finish=is_finish,
    )
```

### 4.3 事件流转

```
Agent生成事件
    ↓
RunManager._handle_agent_event()
    ↓
record_runtime_event()
    ↓
store_script_event() → SQLite
    ↓
事件通过SSE流式返回给前端
    ↓
前端解析并更新UI
```

---

## 5. 数据流向

### 5.1 消息流

```
用户输入
    ↓
前端 ChatPage
    ↓
chatAPI.sendMessage()
    ↓
POST /agents/peanut-agent/runs
    ↓
RunManager.create_run()
    ↓
Agent.arun() → 生成内容
    ↓
SSE流式返回
    ↓
前端接收并显示
```

### 5.2 文件生成流

```
Agent调用 llm_write_file
    ↓
独立LLM流式生成内容
    ↓
emit_file_event() → 内部事件队列
    ↓
ToolCallCompleted事件包含file_url
    ↓
前端解析ToolCallCompleted
    ↓
onFileEvent回调
    ↓
更新fileState
    ↓
显示文件卡片
```

### 5.3 视频分镜流

```
Agent调用 manage_video_clips
    ↓
操作SQLite video_clips表
    ↓
返回成功结果
    ↓
ToolCallCompleted事件
    ↓
前端检测到manage_video_clips完成
    ↓
调用 videoClipsAPI.getClips()
    ↓
GET /api/video_clips/{session_id}
    ↓
更新videoClips状态
    ↓
显示视频编辑器
```

### 5.4 会话管理流

```
首次发送消息
    ↓
后端生成session_id
    ↓
通过SSE返回 {session_id: "xxx"}
    ↓
前端保存到localStorage
    ↓
后续请求携带session_id
    ↓
后端从数据库加载会话历史
    ↓
Agent使用历史上下文
```

---

## 6. 完整交互时序图

### 6.1 用户发送消息并生成规划书

```
用户                前端ChatPage           API Service          后端FastAPI         RunManager          Agent              llm_write_file
 |                      |                      |                      |                   |                   |                      |
 |--输入消息----------->|                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |--sendMessage()------>|                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |--POST /agents/----->|                   |                   |                      |
 |                      |                      |   peanut-agent/runs  |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |--create_run()---->|                   |                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |--生成run_id------>|                      |
 |                      |                      |                      |                   |--保存到数据库---->|                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |--_execute_run()-->|                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |--agent.arun()------->|
 |                      |                      |                      |                   |                   |                      |
 |                      |<--SSE: session_id----|<---------------------|<------------------|<------------------|                      |
 |                      |                      |                      |                   |                   |                      |
 |<--显示session_id-----|                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |--调用brainstorming-->|
 |                      |                      |                      |                   |                   |                      |
 |                      |<--SSE: RunContent----|<---------------------|<------------------|<--文本内容--------|                      |
 |<--显示分析结果-------|                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |--调用plan技能------->|
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |--调用llm_write_file->|
 |                      |                      |                      |                   |                   |                      |
 |                      |<--SSE: ToolCallStarted|<--------------------|<------------------|<------------------|                      |
 |                      |   (llm_write_file)   |                      |                   |                   |                      |
 |<--显示"生成中..."---|                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |--独立LLM生成-->
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |<--流式内容块---
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |--保存文件------>
 |                      |                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |<--返回file_url------|
 |                      |                      |                      |                   |                   |                      |
 |                      |<--SSE: ToolCallCompleted|<------------------|<------------------|<------------------|                      |
 |                      |   (file_url)         |                      |                   |                   |                      |
 |<--显示文件卡片-------|                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |<--SSE: RunContent----|<---------------------|<------------------|<--"规划书已生成"--|                      |
 |<--显示完成消息-------|                      |                      |                   |                   |                      |
 |                      |                      |                      |                   |                   |                      |
 |                      |<--SSE: [DONE]--------|<---------------------|<------------------|<------------------|                      |
 |                      |                      |                      |                   |                   |                      |
```

### 6.2 视频分镜管理流程

```
Agent                manage_video_clips      SQLite              前端API Service      ChatPage
 |                          |                    |                      |                   |
 |--调用manage_video_clips->|                    |                      |                   |
 |   (action: create)       |                    |                      |                   |
 |                          |                    |                      |                   |
 |                          |--INSERT INTO------>|                      |                   |
 |                          |   video_clips      |                      |                   |
 |                          |                    |                      |                   |
 |                          |<--成功-------------|                      |                   |
 |                          |                    |                      |                   |
 |<--返回成功结果-----------|                    |                      |                   |
 |                          |                    |                      |                   |
 |--ToolCallCompleted事件---------------------------------->|                   |
 |   (tool_name: manage_video_clips)                        |                   |
 |                          |                    |                      |                   |
 |                          |                    |                      |--onVideoClipsUpdate()
 |                          |                    |                      |                   |
 |                          |                    |                      |--getClips()------>|
 |                          |                    |                      |                   |
 |                          |                    |<--SELECT * FROM------|                   |
 |                          |                    |   video_clips        |                   |
 |                          |                    |                      |                   |
 |                          |                    |--返回clips列表------>|                   |
 |                          |                    |                      |                   |
 |                          |                    |                      |<--setVideoClips---|
 |                          |                    |                      |                   |
 |                          |                    |                      |                   |--显示视频编辑器
 |                          |                    |                      |                   |
```

---

## 7. 关键技术点

### 7.1 流式响应 (SSE)

**后端**: 通过 `agent.arun(stream=True, stream_events=True)` 生成事件流

**前端**: 使用 `fetch` + `ReadableStream` 接收SSE流

```typescript
const reader = response.body?.getReader();
const decoder = new TextDecoder();

while (true) {
  const { done, value } = await reader.read();
  if (done) break;

  const chunk = decoder.decode(value, { stream: true });
  const lines = chunk.split('\n');

  for (const line of lines) {
    if (line.startsWith('data: ')) {
      const data = line.slice(6);
      const parsed = JSON.parse(data);
      // 处理事件
    }
  }
}
```

### 7.2 会话持久化

**存储位置**:
- 前端: `localStorage` 存储 `session_id`
- 后端: SQLite存储会话消息和状态

**会话恢复**:
```typescript
// 页面加载时
const sessionId = urlSessionId || chatAPI.getCurrentSessionId();
if (sessionId) {
  const history = await chatAPI.fetchSessionMessages(sessionId);
  setMessages(processHistoryMessages(history));
}
```

### 7.3 事件驱动架构

**优势**:
- 解耦: Agent执行和前端展示完全解耦
- 可靠性: 事件持久化到数据库，支持断线重连
- 可扩展: 新增事件类型无需修改核心逻辑
- 可追溯: 所有操作都有事件记录

**事件流**:
```
Agent → Event → Persist → Stream → Frontend → UI Update
```

### 7.4 异步任务管理

**后端**: 使用 `asyncio.create_task` 在后台运行Agent

```python
task = asyncio.create_task(
    self._execute_run(...),
    name=f"agent-run-{run_id}"
)
self._tasks[run_id] = task
```

**优势**:
- 非阻塞: HTTP请求立即返回，Agent在后台运行
- 可取消: 支持通过 `cancel_run()` 取消运行
- 状态追踪: 维护运行状态字典

---

## 8. 常见问题和解决方案

### 8.1 文件事件丢失

**问题**: 前端有时收不到 `file_start` 事件

**原因**: `llm_write_file` 的事件是通过内部队列发送的，不是通过 `record_runtime_event`

**解决方案**: 前端通过解析 `ToolCallStarted` 事件来检测文件生成开始

```typescript
if (parsed.event === 'ToolCallStarted') {
  const toolName = parsed.tool?.tool_name || parsed.tool?.name;
  if (toolName === 'llm_write_file') {
    onFileEvent({ type: 'file_start', ... });
  }
}
```

### 8.2 视频分镜不更新

**问题**: Agent调用 `manage_video_clips` 后前端没有刷新

**原因**: 前端需要主动调用API获取最新数据

**解决方案**: 监听 `ToolCallCompleted` 事件，检测到 `manage_video_clips` 完成后调用 `getClips()`

```typescript
if (parsed.event === 'ToolCallCompleted') {
  const toolName = parsed.tool?.tool_name;
  if (toolName === 'manage_video_clips' && onVideoClipsUpdate) {
    onVideoClipsUpdate();  // 触发刷新
  }
}
```

### 8.3 会话历史加载慢

**问题**: 会话历史消息很多时加载慢

**解决方案**:
- 后端: 限制返回的消息数量
- 前端: 使用虚拟滚动优化渲染
- 数据库: 添加索引优化查询

---

## 9. 总结

### 9.1 核心设计原则

1. **事件驱动**: 所有操作都通过事件传递，解耦组件
2. **流式响应**: 使用SSE实时推送内容，提升用户体验
3. **异步优先**: 后端使用asyncio，前端使用async/await
4. **持久化**: 事件和状态都持久化到数据库，支持恢复
5. **模块化**: Agent、Skills、Tools清晰分离

### 9.2 数据流总结

```
用户输入 → 前端 → API → RunManager → Agent → Skills/Tools → 事件 → 持久化 → SSE → 前端 → UI更新
```

### 9.3 关键交互点

1. **消息发送**: `POST /agents/peanut-agent/runs`
2. **事件接收**: SSE流式响应
3. **文件生成**: `llm_write_file` Tool + `ToolCallCompleted` 事件
4. **视频分镜**: `manage_video_clips` Tool + `GET /api/video_clips`
5. **会话管理**: `session_id` + localStorage + SQLite

---

## 附录

### A. 关键文件清单

**后端**:
- `main.py`: FastAPI应用入口
- `runtime/run_manager.py`: 运行管理器
- `runtime/event.py`: 事件系统
- `agent/agent.py`: Agent定义
- `agent/tools/document.py`: 文件生成工具
- `agent/tools/video_clips.py`: 视频分镜工具

**前端**:
- `web/src/services/api.ts`: API服务
- `web/src/components/ChatPage/ChatPage.tsx`: 聊天页面
- `web/src/components/ChatPage/DocumentPanel.tsx`: 文档面板
- `web/src/components/ChatPage/VideoEditor.tsx`: 视频编辑器

### B. 数据库表结构

**script_events** (事件表):
```sql
CREATE TABLE script_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload TEXT,
    is_finish BOOLEAN DEFAULT 0,
    created_at REAL
);
```

**video_clips** (视频分镜表):
```sql
CREATE TABLE video_clips (
    clip_id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    clip_number TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    text TEXT,
    thumbnail_url TEXT,
    start_time_ms INTEGER DEFAULT 0,
    sort_order INTEGER DEFAULT 0,
    metadata TEXT,
    created_at REAL,
    updated_at REAL
);
```

**agent_sessions** (会话表):
```sql
CREATE TABLE agent_sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT,
    agent_id TEXT,
    agent_data TEXT,
    created_at REAL,
    updated_at REAL
);
```

---

**文档版本**: v1.0  
**最后更新**: 2024年  
**作者**: AI Assistant
