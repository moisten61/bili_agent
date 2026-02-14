---
name: audio-generate
description: 语音合成技能 - 将文本转换为语音音频 (TTS)
metadata:
  tags: audio, tts, speech, voice, synthesis
---

# 语音合成技能 (Audio Generate)

## 概述

本技能通过调用 TTS (Text-to-Speech) 服务将文本转换为语音音频，并返回带有时间戳的字幕信息。

## 能力说明

### 语音生成

将文本内容转换为语音音频，支持多种音色选择。

**调用方式：**

使用 `http_request` 工具调用 API：

```
endpoint: /api/generate_speech
method: POST
data: {
    "text": "要转换的文本内容",
    "voice_id": "音色ID",
    "voice_engine": "TTS引擎"
}
```

**请求参数：**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| text | string | 是 | - | 要转换为语音的文本内容 |
| voice_id | string | 否 | male-qn-jingying | 音色ID |
| voice_engine | string | 否 | minimax | TTS引擎 |

**支持的音色：**

| 音色ID | 描述 |
|--------|------|
| male-qn-jingying | 男声-青年精英 |
| female-qn-yujie | 女声-御姐 |

**返回结果：**

```json
{
    "success": true,
    "audio_url": "音频文件URL",
    "duration_ms": 音频时长(毫秒),
    "duration_seconds": 音频时长(秒),
    "srt_text": "SRT字幕文本",
    "subtitle_entries": 字幕条目数,
    "audio_meta": [
        {
            "start_time": 开始时间(毫秒),
            "end_time": 结束时间(毫秒),
            "text": "字幕文本"
        }
    ]
}
```

## 使用场景

- 视频旁白配音生成
- 文稿转语音
- 多语言配音需求
- 视频解说生成

## 调用示例

当用户需要为视频文稿生成语音时：

```python
result = await http_request(
    endpoint="/api/generate_speech",
    method="POST",
    data={
        "text": "欢迎收看本期视频，今天我们来聊聊人工智能的发展。",
        "voice_id": "male-qn-jingying",
        "voice_engine": "minimax"
    }
)
```

## 注意事项

1. 文本长度会影响生成时间，较长文本可能需要更多处理时间
2. 返回的 `audio_meta` 包含逐句的时间戳，可用于字幕同步
3. `srt_text` 是标准 SRT 格式的字幕文本，可直接用于视频字幕
