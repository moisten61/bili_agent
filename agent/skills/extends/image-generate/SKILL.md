---
name: image-generate
description: 图像生成与分析技能 - AI图像生成及图像内容分析
metadata:
  tags: image, generate, analyze, ai, vision
---

# 图像生成与分析技能 (Image Generate & Analyze)

## 概述

本技能提供 AI 图像生成和图像内容分析能力，支持文生图、图生图以及图像理解分析。

## 能力说明

### 1. 图像生成

根据文本描述生成图像，支持多种宽高比和参考图片。

**调用方式：**

使用 `http_request` 工具调用 API：

```
endpoint: /api/image/generate
method: POST
data: {
    "prompt": "图像描述",
    "aspect_ratio": "宽高比",
    "image_urls": ["参考图URL"],
    "system_prompt": "系统提示词"
}
```

**请求参数：**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| prompt | string | 是 | - | 图像描述文本 |
| aspect_ratio | string | 否 | 9:16 | 图像宽高比 |
| image_urls | array | 否 | null | 参考图片URL列表（图生图模式） |
| images_base64 | array | 否 | null | 参考图片Base64列表 |
| system_prompt | string | 否 | null | 系统提示词，用于引导生成风格 |

**支持的宽高比：**

| 宽高比 | 适用场景 |
|--------|----------|
| 9:16 | 竖屏视频、手机壁纸 |
| 16:9 | 横屏视频、电脑壁纸 |
| 1:1 | 头像、社交媒体封面 |
| 4:3 | 传统照片比例 |
| 3:4 | 竖版照片 |

**返回结果：**

```json
{
    "success": true,
    "mode": "text-to-image",
    "outputs": [
        {
            "filename": "生成的文件名",
            "path": "文件相对路径",
            "url": "图片访问URL",
            "size_mb": 文件大小(MB),
            "mime_type": "image/png"
        }
    ],
    "prompt": "使用的提示词"
}
```

### 2. 图像分析

分析图像内容，回答关于图像的问题。

**调用方式：**

使用 `http_request` 工具调用 API：

```
endpoint: /api/image/analyze
method: POST
data: {
    "image_url": "图片URL",
    "prompt": "分析问题"
}
```

**请求参数：**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| image_url | string | 是 | - | 要分析的图片URL |
| prompt | string | 否 | Describe this image in detail. | 分析问题或指令 |

**返回结果：**

```json
{
    "success": true,
    "result": "图像分析结果文本"
}
```

## 使用场景

- 视频封面图生成
- 视频中的插图/配图生成
- 根据参考图风格生成新图
- 分析图片内容用于描述或标注
- AI 创意图像生成

## 调用示例

### 文生图示例

```python
result = await http_request(
    endpoint="/api/image/generate",
    method="POST",
    data={
        "prompt": "一只可爱的橘猫坐在窗台上，阳光透过窗户照在它身上，温馨的室内场景",
        "aspect_ratio": "16:9"
    }
)
```

### 图生图示例

```python
result = await http_request(
    endpoint="/api/image/generate",
    method="POST",
    data={
        "prompt": "将这张照片转换为水彩画风格",
        "aspect_ratio": "1:1",
        "image_urls": ["https://example.com/reference.jpg"]
    }
)
```

### 图像分析示例

```python
result = await http_request(
    endpoint="/api/image/analyze",
    method="POST",
    data={
        "image_url": "https://example.com/image.jpg",
        "prompt": "这张图片中有哪些物体？请详细描述场景。"
    }
)
```

## 注意事项

1. 图像生成可能需要较长时间，请耐心等待
2. 提供 `image_urls` 或 `images_base64` 时自动切换为图生图模式
3. `system_prompt` 可用于统一多张图片的生成风格
4. 图像分析支持多种问答形式，可以询问图片中的具体内容
5. 生成的图片会自动保存，通过返回的 URL 可直接访问
