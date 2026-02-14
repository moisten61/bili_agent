# 视频分镜列表功能说明

## 功能概述

视频分镜列表功能允许在Chat页面左侧展示视频的分镜信息，包括分镜编号、时长、文本内容等。Agent可以通过工具自动创建和管理这些数据。

## 前端展示

- **位置**: Chat页面左侧侧边栏
- **显示条件**: 当有视频分镜数据时自动显示，无数据时隐藏
- **内容**: 分镜编号、时长、文本、缩略图（可选）
- **交互**: 可收起/展开，不影响右侧文件面板

## 使用方式

### 1. Agent自动创建（推荐）

当用户确认创作规划书后，`todo` 技能会自动：

1. 输出TodoList任务清单
2. 调用 `manage_video_clips` 工具创建视频分镜数据
3. 前端自动显示左侧分镜列表

**示例对话流程**：

```
用户: 帮我制作一个关于奶酪的视频
Agent: [调用 plan 技能生成创作规划书]
用户: 已确认创作规划书
Agent: [输出TodoList] + [自动创建视频分镜数据]
前端: 左侧显示分镜列表
```

### 2. 直接调用工具

Agent也可以在任何时候直接调用工具管理分镜数据：

```python
# 创建/替换视频分镜
manage_video_clips(
    action="replace",
    session_id="当前会话ID",
    clips=[
        {
            "clip_number": "镜01",
            "duration_ms": 6000,
            "text": "亲人们！",
            "start_time_ms": 0,
            "sort_order": 0
        },
        {
            "clip_number": "镜02",
            "duration_ms": 8320,
            "text": "谁还没被朋友教唆买过奶酪呢？",
            "start_time_ms": 6000,
            "sort_order": 1
        }
    ]
)

# 获取现有分镜
manage_video_clips(
    action="get",
    session_id="当前会话ID"
)

# 更新单个分镜
manage_video_clips(
    action="update",
    session_id="当前会话ID",
    clip_id=1,
    clips=[{"text": "新的文本内容"}]
)

# 删除分镜
manage_video_clips(
    action="delete",
    session_id="当前会话ID",
    clip_id=1
)
```

## 数据结构

### VideoClip 字段说明

| 字段          | 类型   | 必填 | 说明                         |
| ------------- | ------ | ---- | ---------------------------- |
| clip_number   | string | ✅    | 分镜编号，如："镜01", "镜02" |
| duration_ms   | number | ✅    | 分镜时长（毫秒）             |
| text          | string | ✅    | 分镜文本内容                 |
| thumbnail_url | string | ❌    | 缩略图URL                    |
| start_time_ms | number | ❌    | 起始时间（毫秒），默认0      |
| sort_order    | number | ❌    | 排序顺序，默认0              |

### 示例数据

```json
{
  "clips": [
    {
      "clip_number": "镜01",
      "duration_ms": 6000,
      "text": "亲人们！",
      "start_time_ms": 0,
      "sort_order": 0
    },
    {
      "clip_number": "镜02",
      "duration_ms": 8320,
      "text": "谁还没被朋友教唆买过奶酪呢？",
      "start_time_ms": 6000,
      "sort_order": 1
    },
    {
      "clip_number": "镜03",
      "duration_ms": 6000,
      "text": "日有朋友来我家玩，没想到冰箱里看到奶酪",
      "start_time_ms": 14320,
      "sort_order": 2
    }
  ]
}
```

## API接口

### 后端API

- `GET /api/video_clips/{session_id}` - 获取会话的所有分镜
- `POST /api/video_clips/` - 创建单个分镜
- `POST /api/video_clips/batch` - 批量创建分镜
- `POST /api/video_clips/replace/{session_id}` - 替换所有分镜
- `PUT /api/video_clips/{clip_id}` - 更新分镜
- `DELETE /api/video_clips/{clip_id}` - 删除分镜
- `DELETE /api/video_clips/session/{session_id}` - 删除会话的所有分镜

### 前端API

```typescript
import { videoClipsAPI } from './services/api';

// 获取分镜列表
const clips = await videoClipsAPI.getClips(sessionId);

// 替换分镜列表
await videoClipsAPI.replaceClips(sessionId, clips);

// 删除所有分镜
await videoClipsAPI.deleteClips(sessionId);
```

## 测试方法

### 方式1：通过对话测试

1. 启动后端服务：`./start_chat_server.sh`
2. 启动前端：`cd web && npm run dev`
3. 打开浏览器访问 `http://localhost:5173`
4. 进行对话：

   ```
   用户: 帮我制作一个关于奶酪的美食视频
   Agent: [生成创作规划书]
   用户: 已确认创作规划书
   Agent: [输出TodoList并创建视频分镜]
   ```

5. 观察左侧是否显示分镜列表

### 方式2：直接API测试

```bash
# 创建测试数据
curl -X POST "http://localhost:8000/api/video_clips/replace/test-session-123" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "test-session-123",
    "clips": [
      {
        "session_id": "test-session-123",
        "clip_number": "镜01",
        "duration_ms": 6000,
        "text": "亲人们！",
        "start_time_ms": 0,
        "sort_order": 0
      },
      {
        "session_id": "test-session-123",
        "clip_number": "镜02",
        "duration_ms": 8320,
        "text": "谁还没被朋友教唆买过奶酪呢？",
        "start_time_ms": 6000,
        "sort_order": 1
      }
    ]
  }'

# 查询数据
curl "http://localhost:8000/api/video_clips/test-session-123"
```

### 方式3：前端独立测试

在 ChatPage 组件中，可以手动调用：

```typescript
// 在 useEffect 中添加测试代码
useEffect(() => {
  const testClips = async () => {
    const sessionId = chatAPI.getCurrentSessionId();
    if (sessionId) {
      await videoClipsAPI.replaceClips(sessionId, [
        {
          clip_number: "镜01",
          duration_ms: 6000,
          text: "亲人们！",
          start_time_ms: 0,
          sort_order: 0
        },
        {
          clip_number: "镜02",
          duration_ms: 8320,
          text: "谁还没被朋友教唆买过奶酪呢？",
          start_time_ms: 6000,
          sort_order: 1
        }
      ]);

      const clips = await videoClipsAPI.getClips(sessionId);
      setVideoClips(clips);
      setShowClipsSidebar(true);
    }
  };

  testClips();
}, []);
```

## 技术实现

### 数据库

- 表名：`video_clips`
- 位置：`samples/planner.db`
- ORM：`storage/tables/video_clips.py`

### 后端

- API路由：`routes/video_clips.py`
- Agent工具：`agent/tools/video_clips.py`
- 技能定义：`agent/skills/basic/todo/SKILL.md`

### 前端

- 组件：`web/src/components/ChatPage/VideoClipsSidebar.tsx`
- API服务：`web/src/services/api.ts` (videoClipsAPI)
- 主页面：`web/src/components/ChatPage/ChatPage.tsx`

## 常见问题

### Q: 为什么左侧没有显示分镜列表？

A: 检查以下几点：

1. 数据库中是否有数据（调用GET接口查询）
2. 前端是否正确加载了数据（查看Network标签）
3. showClipsSidebar状态是否为true

### Q: 如何清空分镜数据？

A: 调用 `manage_video_clips(action="replace", session_id="xxx", clips=[])`

### Q: 如何修改分镜数据的格式？

A: 修改 `storage/tables/video_clips.py` 中的 VideoClip 模型

### Q: 前端如何实时更新分镜数据？

A: 在消息发送完成后（handleSend的finally块中），会自动刷新分镜数据
