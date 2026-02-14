---
name: todo
description: "制作任务追踪技能 - 在用户确认创作规划书后，生成结构化的TodoList并调用API执行任务，更新视频场景数据"
---

# 制作任务追踪技能 (Todo)

## 概述

本技能用于在用户确认创作规划书后，自动生成结构化的任务列表（TodoList），并通过调用 extends 中的能力（API）执行任务，实时更新视频场景数据。

## 可用能力列表（仅限以下三种）

任务类型**只能**是以下三种能力，通过 `http_request` 工具调用对应API：

| 能力名称 | 技能ID | API端点 | 说明 |
|---------|--------|---------|------|
| 语音合成 | audio-generate | POST /api/generate_speech | 将文本转换为语音音频，返回音频URL和字幕时间戳 |
| 素材搜索 | video-material-search | POST /api/search_video_material | 根据场景描述搜索视频素材 |
| 图像生成 | image-generate | POST /api/image/generate | 根据描述生成图像 |

## 使用场景

- 用户确认了创作规划书后，自动生成对应的制作任务清单
- 根据规划书中的场景逐个调用API执行任务
- 收集API返回结果，更新视频场景数据（VideoData格式）

## TodoList 输出格式

当用户确认规划书后，必须使用以下标记格式输出任务列表：

```
<!--TODO_START-->
{
  "title": "开始制作流程，逐场景执行制作任务",
  "groups": [
    {
      "id": "scene_01",
      "icon": "🎬",
      "title": "场景01 - 开场引入",
      "tasks": [
        { "id": "s1_audio", "name": "语音合成", "status": "pending", "skill": "audio-generate", "scene_index": 0 },
        { "id": "s1_video", "name": "素材搜索", "status": "pending", "skill": "video-material-search", "scene_index": 0 }
      ]
    },
    {
      "id": "scene_02",
      "icon": "🎬",
      "title": "场景02 - 核心内容",
      "tasks": [
        { "id": "s2_audio", "name": "语音合成", "status": "pending", "skill": "audio-generate", "scene_index": 1 },
        { "id": "s2_video", "name": "素材搜索", "status": "pending", "skill": "video-material-search", "scene_index": 1 }
      ]
    }
  ]
}
<!--TODO_END-->
```

## 任务状态更新

在执行每个具体任务时，使用以下标记更新任务状态：

```
<!--TODO_UPDATE-->
{"id": "s1_audio", "status": "in_progress"}
<!--TODO_UPDATE_END-->
```

任务完成后：

```
<!--TODO_UPDATE-->
{"id": "s1_audio", "status": "completed"}
<!--TODO_UPDATE_END-->
```

## 任务状态说明

| 状态 | 含义 | 前端展示 |
|------|------|---------|
| pending | 等待执行 | 灰色叉号，文字半透明 |
| in_progress | 正在执行 | 旋转动画，文字高亮 |
| completed | 已完成 | 绿色勾选，文字正常 |

## 任务分组规则

根据创作规划书的场景规划，为每个场景生成一组任务：

### 每个场景的标准任务流程

1. **语音合成 (audio-generate)**: 将场景的口播文案转换为语音
2. **素材搜索 (video-material-search)**: 根据场景描述搜索视频素材
3. **图像生成 (image-generate)**: 可选，当需要生成封面或特殊画面时使用

## 执行流程

1. 用户发送"已确认创作规划书"或类似确认消息
2. 解析创作规划书中的场景列表
3. 输出包含 `<!--TODO_START-->...<!--TODO_END-->` 标记的完整任务列表
4. **逐场景执行API调用**：
   - 调用 `/api/generate_speech` 生成场景语音，获取 audio_url、duration_ms、audio_meta
   - 调用 `/api/search_video_material` 搜索视频素材，获取 video_url
5. 每开始一个任务时输出 `<!--TODO_UPDATE-->` 将状态改为 `in_progress`
6. 每完成一个任务时输出 `<!--TODO_UPDATE-->` 将状态改为 `completed`
7. **⚠️ 每完成一个场景的所有任务后，立即调用 `manage_video_clips` 工具保存该场景数据**
8. 继续处理下一个场景，重复步骤4-7
9. 所有场景处理完成后，确保所有数据都已保存

## ⚠️ 关键要求：实时保存数据

**必须在每个场景完成后立即调用 `manage_video_clips` 工具保存数据！**

不要等到所有场景都完成才保存，因为：
- 对话可能在中途结束
- 用户需要实时看到进度
- 防止数据丢失

每完成一个场景后，调用：
```python
manage_video_clips(
    action="create",  # 使用 create 添加单个分镜
    clips=[{
        "clip_number": "镜01",
        "duration_ms": 14744,
        "text": "场景口播文案...",
        "thumbnail_url": "视频素材URL或音频URL",
        "start_time_ms": 0,
        "sort_order": 0,
        "metadata": {
            "audio_url": "...",
            "audio_meta": [...],
            "video_url": "..."
        }
    }]
)
```

## API 调用示例

### 1. 语音合成 (audio-generate)

```python
result = await http_request(
    endpoint="/api/generate_speech",
    method="POST",
    data={
        "text": "场景的完整口播文案...",
        "voice_id": "male-qn-jingying",
        "voice_engine": "minimax"
    }
)
# 返回结果:
# {
#     "success": true,
#     "audio_url": "http://..../audio.wav",
#     "duration_ms": 7960,
#     "audio_meta": [
#         {"start_time": 0, "end_time": 780, "text": "一天前"},
#         {"start_time": 780, "end_time": 3600, "text": "日本自民党以1955年成立以来"}
#     ]
# }
```

### 2. 素材搜索 (video-material-search)

```python
result = await http_request(
    endpoint="/api/search_video_material",
    method="POST",
    data={
        "sentences": [
            {
                "text": "场景画面描述...",
                "audio_duration_ms": 7960  # 使用语音合成返回的duration_ms
            }
        ]
    }
)
# 返回结果:
# {
#     "success": true,
#     "video_urls": ["http://..../video.mp4"]
# }
```

## 视频场景数据格式 (VideoData)

执行完所有任务后，必须调用 `manage_video_clips` 工具更新场景数据。数据格式必须符合以下结构：

```json
{
  "version": 1,
  "aspectRatio": 2,
  "totalSize": 0,
  "is_set_bgm": 1,
  "bgm_volume": 30,
  "shots": [
    {
      "media": {
        "trimInMs": 0,
        "trimOutMs": 7960,
        "durationMs": 7960,
        "description": "场景描述",
        "displayName": "场景01",
        "url": "http://....../video.mp4",
        "clipId": "clip_001",
        "inAnimation": { "id": 0, "url": "" },
        "speedRate": 1
      },
      "audio": {
        "trimInMs": 0,
        "trimOutMs": 7960,
        "durationMs": 7960,
        "description": "",
        "displayName": "",
        "url": "http://....../audio.wav",
        "voiceId": "male-qn-jingying",
        "voiceName": "生动解说",
        "speedRate": 1
      },
      "caption": [
        {
          "inPointMs": 0,
          "outPointMs": 780,
          "durationMs": 780,
          "content": "一天前",
          "fontSize": 42,
          "fontColor": "#FFFFFF",
          "outlineColor": "#000000",
          "outlineThick": 80
        }
      ]
    }
  ]
}
```

### 字段说明

#### shots[].media (视频素材)
| 字段 | 类型 | 说明 |
|------|------|------|
| trimInMs | number | 裁剪起点（毫秒），通常为0 |
| trimOutMs | number | 裁剪终点（毫秒），等于durationMs |
| durationMs | number | 素材时长（毫秒），使用音频时长 |
| description | string | 场景描述 |
| displayName | string | 显示名称 |
| url | string | 视频素材URL（来自素材搜索结果） |
| clipId | string | 分镜ID，格式如 "clip_001" |
| inAnimation | object | 入场动画配置 |
| speedRate | number | 播放速率，默认1 |

#### shots[].audio (音频)
| 字段 | 类型 | 说明 |
|------|------|------|
| trimInMs | number | 裁剪起点（毫秒），通常为0 |
| trimOutMs | number | 裁剪终点（毫秒），等于durationMs |
| durationMs | number | 音频时长（毫秒），来自TTS返回 |
| url | string | 音频URL（来自语音合成结果） |
| voiceId | string | 音色ID |
| voiceName | string | 音色名称 |
| speedRate | number | 播放速率，默认1 |

#### shots[].caption (字幕数组)
| 字段 | 类型 | 说明 |
|------|------|------|
| inPointMs | number | 字幕开始时间（毫秒），来自audio_meta.start_time |
| outPointMs | number | 字幕结束时间（毫秒），来自audio_meta.end_time |
| durationMs | number | 字幕持续时间（毫秒） |
| content | string | 字幕文本，来自audio_meta.text |
| fontSize | number | 字体大小，默认42 |
| fontColor | string | 字体颜色，默认"#FFFFFF" |
| outlineColor | string | 描边颜色，默认"#000000" |
| outlineThick | number | 描边粗细，默认80 |

## 场景数据构建流程

1. **从语音合成结果获取**：
   - `audio.url` ← result.audio_url
   - `audio.durationMs` ← result.duration_ms
   - `caption` 数组 ← 遍历 result.audio_meta，转换字段名

2. **从素材搜索结果获取**：
   - `media.url` ← result.video_urls[0]

3. **计算字段**：
   - `media.durationMs` ← audio.durationMs（视频时长与音频对齐）
   - `media.trimOutMs` ← media.durationMs
   - `audio.trimOutMs` ← audio.durationMs

4. **设置默认值**：
   - `media.trimInMs` = 0
   - `media.speedRate` = 1
   - `audio.trimInMs` = 0
   - `audio.voiceId` = "male-qn-jingying"
   - `audio.voiceName` = "生动解说"
   - 字幕样式使用默认值

## 关键原则

- **直接输出**: 任务清单必须直接在消息中输出，**禁止使用 llm_write_file 工具**
- **只用指定能力**: 任务只能使用 audio-generate、video-material-search、image-generate 三种能力
- **API调用执行**: 每个任务通过 `http_request` 工具调用对应API
- **即时反馈**: 每个任务状态变更时立即输出更新标记
- **数据格式严格**: 最终输出的 VideoData 必须严格符合格式要求
- **逐场景处理**: 按场景顺序依次处理，确保数据完整性
- **⚠️ 实时保存数据**: **每完成一个场景后立即调用 `manage_video_clips` 工具**保存该场景数据，不要等所有场景完成

## ⚠️ 重要：实时数据持久化

**每完成一个场景的语音合成和素材搜索后，必须立即调用 `manage_video_clips` 工具保存该场景数据！**

### 为什么要实时保存？
1. 对话可能在任务中途结束（token 限制、网络问题等）
2. 用户需要实时看到制作进度
3. 防止已完成的工作因意外中断而丢失

### 保存时机
- ✅ 场景01的语音+素材都完成 → 立即调用 `manage_video_clips(action="create", ...)` 保存场景01
- ✅ 场景02的语音+素材都完成 → 立即调用 `manage_video_clips(action="create", ...)` 保存场景02
- ❌ 不要等所有场景都完成才保存

### 调用示例

```python
# 每完成一个场景就调用一次
manage_video_clips(
    action="create",  # 添加单个分镜
    clips=[{
        "clip_number": "镜01",
        "duration_ms": 16579,  # 来自语音合成的 duration_ms
        "text": "场景口播文案...",
        "thumbnail_url": "视频素材URL或音频URL",
        "start_time_ms": 0,  # 第一个场景从0开始，后续场景累加
        "sort_order": 0,  # 场景序号：0, 1, 2, ...
        "metadata": {
            "audio_url": "音频URL",
            "audio_meta": [...],
            "video_url": "视频URL"
        }
    }]
)
```

如果不调用 `manage_video_clips` 工具，API `/api/video_clips/{session_id}` 将返回空数据，前端将无法显示任何视频分镜。

