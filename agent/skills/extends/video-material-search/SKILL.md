---
name: video-material-search
description: 视频素材搜索技能 - 根据场景描述搜索匹配的视频素材
metadata:
  tags: video, material, search, scene, footage
---

# 视频素材搜索技能 (Video Material Search)

## 概述

本技能根据场景描述和音频时长搜索匹配的视频素材，用于视频制作中的画面配图。

## 能力说明

### 素材搜索

根据多个场景描述及其对应的音频时长，批量搜索匹配的视频素材。

**调用方式：**

使用 `http_request` 工具调用 API：

```
endpoint: /api/search_video_material
method: POST
data: {
    "sentences": [
        {
            "text": "场景描述文本",
            "audio_duration_ms": 音频时长(毫秒)
        }
    ]
}
```

**请求参数：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| sentences | array | 是 | 场景列表 |

**sentences 数组元素：**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| text | string | 是 | 场景描述文本，用于匹配视频内容 |
| audio_duration_ms | integer | 是 | 该场景对应的音频时长（毫秒） |

**返回结果：**

```json
{
    "success": true,
    "video_urls": ["视频素材URL1", "视频素材URL2"],
    "count": 素材数量,
    "message": "搜索结果说明"
}
```

## 使用场景

- 根据文稿内容自动匹配视频画面
- 批量搜索多个场景的视频素材
- 视频二次创作素材查找
- AI视频自动化生成流程中的素材采集

## 调用示例

当需要为多个场景搜索视频素材时：

```python
result = await http_request(
    endpoint="/api/search_video_material",
    method="POST",
    data={
        "sentences": [
            {
                "text": "阳光明媚的海滩，海浪轻轻拍打沙滩",
                "audio_duration_ms": 5000
            },
            {
                "text": "繁华的城市街道，车水马龙",
                "audio_duration_ms": 4000
            },
            {
                "text": "宁静的森林小径，阳光透过树叶",
                "audio_duration_ms": 6000
            }
        ]
    }
)
```

## 工作流程

1. 收集场景描述（通常来自文稿分段）
2. 获取每个场景对应的音频时长（通常来自 TTS 生成结果）
3. 调用素材搜索接口
4. 根据返回的视频 URL 进行后续视频合成

## 注意事项

1. 场景描述应尽量具体，便于精确匹配素材
2. `audio_duration_ms` 用于确保素材时长与音频匹配
3. 返回的视频 URL 数量与 sentences 数量对应
4. 搜索结果按场景顺序排列
