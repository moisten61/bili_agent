"""通用 HTTP 请求工具 - 供 Agent 调用的网络请求能力"""

import logging
import os
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


async def http_request(
    endpoint: str,
    method: str = "POST",
    data: Optional[dict] = None,
    params: Optional[dict] = None,
    headers: Optional[dict] = None,
    base_url: Optional[str] = None,
) -> dict:
    """
    通用 HTTP 请求工具

    用于调用外部 API 服务，由 skill 指定具体的端点和参数。

    Args:
        endpoint: API 端点路径（如 "/api/generate_speech"）
        method: HTTP 方法（GET, POST, PUT, DELETE）
        data: 请求体数据（JSON 格式）
        params: URL 查询参数
        headers: 自定义请求头
        base_url: API 服务基础 URL（默认使用环境变量 API_SERVICE_URL）

    Returns:
        API 响应数据（字典格式）

    Example:
        # 由 skill 指定调用方式
        result = await http_request(
            endpoint="/api/generate_speech",
            method="POST",
            data={"text": "你好", "voice_id": "male-qn-jingying"}
        )
    """
    base = base_url or os.getenv("API_SERVICE_URL", "http://localhost:8000")
    base = base.rstrip("/")

    url = endpoint if endpoint.startswith("http") else f"{base}{endpoint}"

    logger.info(f"📡 {method} {url}")

    async with httpx.AsyncClient(timeout=120) as client:
        try:
            response = await client.request(
                method=method, url=url, json=data, params=params, headers=headers
            )
            response.raise_for_status()

            result = response.json()
            logger.info(f"✅ Request successful: {method} {endpoint}")
            return result

        except httpx.HTTPError as e:
            logger.error(f"❌ Request failed: {method} {endpoint} - {str(e)}")
            return {"success": False, "error": str(e)}
