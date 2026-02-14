import base64
import os
import re
import ssl
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiohttp

from helper.model_selector.config import get_config


class NanoBananaService:
    """Nano Banana Image Generation Service using OpenAI-compatible API."""

    def __init__(self, system_prompt: Optional[str] = None):
        # 从 config 获取 openai provider 配置
        config = get_config()
        openai_provider = config.providers.get("openai")

        if not openai_provider:
            raise ValueError("OpenAI provider not configured in config/models.toml")

        self.api_key = openai_provider.api_key
        self.api_base_url = openai_provider.base_url or "https://llmapi.bilibili.co/v1"
        self.model = "nano-banana-pro"
        self.system_prompt = system_prompt

        if not self.api_key:
            raise ValueError("OpenAI API key not found in config")

        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        # Output directory for generated images
        self.output_dir = Path(__file__).parent.parent / "public" / "output"
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Get server URL from environment or use default
        server_host = os.getenv("SERVER_HOST", "localhost")
        server_port = os.getenv("PORT", "8000")
        self.server_url = f"http://{server_host}:{server_port}"

    def _generate_filename(self, prefix: str, mime_type: str) -> str:
        """Generate unique filename with timestamp."""
        mime_extension_map = {
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/gif": ".gif",
            "image/webp": ".webp",
        }
        extension = mime_extension_map.get(mime_type, ".png")
        unique_id = str(uuid.uuid4()).replace("-", "")[:16]
        return f"{prefix}_{unique_id}{extension}"

    def _decode_data_url(self, data_url: str) -> Dict[str, Any]:
        """Decode data URL to mime type and data."""
        pattern = r"data:([^;]+);base64,(.+)"
        match = re.match(pattern, data_url)
        if match:
            return {
                "mime_type": match.group(1),
                "data": base64.b64decode(match.group(2)),
            }
        # Fallback: assume it's raw base64
        return {"mime_type": "image/png", "data": base64.b64decode(data_url)}

    def _save_image(
        self, data: bytes, mime_type: str, prefix: str = "generated_image"
    ) -> Dict[str, Any]:
        """Save image data to file and return metadata."""
        filename = self._generate_filename(prefix, mime_type)
        filepath = self.output_dir / filename

        with open(filepath, "wb") as f:
            f.write(data)

        size_mb = len(data) / (1024 * 1024)

        # Return both relative path and full URL
        relative_path = f"/output/{filename}"
        full_url = f"{self.server_url}{relative_path}"

        return {
            "filename": filename,
            "path": relative_path,
            "url": full_url,
            "size_mb": round(size_mb, 4),
            "mime_type": mime_type,
        }

    def _extract_images_from_response(
        self, response_data: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Extract and save images from API response."""
        outputs = []
        message = response_data.get("choices", [{}])[0].get("message", {})

        # Check images field
        if "images" in message and isinstance(message["images"], list):
            for item in message["images"]:
                image_url = item.get("image_url", {}).get("url")
                if image_url:
                    decoded = self._decode_data_url(image_url)
                    output = self._save_image(decoded["data"], decoded["mime_type"])
                    outputs.append(output)

        # Check content field for base64 images
        content = message.get("content", "")
        if isinstance(content, str):
            outputs.extend(self._extract_from_text(content))
        elif isinstance(content, list):
            text_parts = [
                part.get("text", "") for part in content if isinstance(part, dict)
            ]
            full_text = " ".join(text_parts)
            outputs.extend(self._extract_from_text(full_text))

        return outputs

    def _extract_from_text(self, text: str) -> List[Dict[str, Any]]:
        """Extract base64 images from text content."""
        outputs = []
        pattern = r"data:([^;]+);base64,([A-Za-z0-9+/=]+)"
        matches = re.finditer(pattern, text)

        for match in matches:
            mime_type = match.group(1)
            data = base64.b64decode(match.group(2))
            output = self._save_image(data, mime_type)
            outputs.append(output)

        return outputs

    async def download_and_encode(self, url: str) -> str:
        """Download image from URL and encode to base64."""
        # Create SSL context that doesn't verify certificates (for development)
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

        connector = aiohttp.TCPConnector(ssl=ssl_context)
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.get(
                url, timeout=aiohttp.ClientTimeout(total=60)
            ) as response:
                if response.status != 200:
                    raise Exception(f"Failed to download image: HTTP {response.status}")

                content_type = response.headers.get("content-type", "image/png")
                data = await response.read()
                encoded = base64.b64encode(data).decode("utf-8")
                return f"data:{content_type};base64,{encoded}"

    async def generate_image(
        self,
        prompt: str,
        aspect_ratio: str = "9:16",
        image_urls: Optional[List[str]] = None,
        images_base64: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Generate image using text prompt and optional reference images.

        Args:
            prompt: Text description of the image to generate
            aspect_ratio: Image aspect ratio (e.g., "9:16", "16:9")
            image_urls: List of reference image URLs
            images_base64: List of reference images in base64 format

        Returns:
            Dictionary with generated image outputs
        """
        # Collect all encoded images
        encoded_inputs = []

        # Process base64 images
        if images_base64:
            for base64_img in images_base64:
                if base64_img:
                    # Ensure proper data URL format
                    if not base64_img.startswith("data:"):
                        base64_img = f"data:image/png;base64,{base64_img}"
                    encoded_inputs.append(base64_img)

        # Process URL images
        if image_urls:
            for url in image_urls:
                if url:
                    try:
                        encoded = await self.download_and_encode(url)
                        encoded_inputs.append(encoded)
                    except Exception as e:
                        print(f"Failed to download image from {url}: {e}")

        # Build request
        messages = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})

        if encoded_inputs:
            # Image-to-image mode
            content_array = []
            for data_url in encoded_inputs:
                content_array.append(
                    {"type": "image_url", "image_url": {"url": data_url}}
                )
            content_array.append({"type": "text", "text": prompt})
            messages.append({"role": "user", "content": content_array})
        else:
            # Text-to-image mode
            messages.append({"role": "user", "content": prompt})

        request_data = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "image_config": {"aspect_ratio": aspect_ratio},
        }

        # Create SSL context that doesn't verify certificates (for development)
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

        connector = aiohttp.TCPConnector(ssl=ssl_context)
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.post(
                f"{self.api_base_url}/chat/completions",
                json=request_data,
                headers=self.headers,
                timeout=aiohttp.ClientTimeout(total=300),
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(
                        f"Image generation error: {response.status} - {error_text}"
                    )

                response_data = await response.json()

        # Extract and save images
        outputs = self._extract_images_from_response(response_data)

        if not outputs:
            raise Exception("No image data found in response")

        return {
            "success": True,
            "mode": "image-to-image" if encoded_inputs else "text-to-image",
            "outputs": outputs,
            "prompt": prompt,
        }

    async def analyze_image(self, image_url: str, prompt: str) -> str:
        """
        Analyze an image using vision API.

        Args:
            image_url: URL of the image to analyze
            prompt: Question or analysis request about the image

        Returns:
            Analysis result text
        """
        try:
            # Download and encode image
            encoded_image = await self.download_and_encode(image_url)

            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": encoded_image}},
                        {"type": "text", "text": prompt},
                    ],
                }
            ]

            request_data = {"model": self.model, "messages": messages, "stream": False}

            # Create SSL context that doesn't verify certificates (for development)
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE

            connector = aiohttp.TCPConnector(ssl=ssl_context)
            async with aiohttp.ClientSession(connector=connector) as session:
                async with session.post(
                    f"{self.api_base_url}/chat/completions",
                    json=request_data,
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=60),
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        return f"Error analyzing image: {error_text}"

                    response_data = await response.json()
                    return response_data["choices"][0]["message"]["content"]

        except Exception as e:
            return f"Error analyzing image: {str(e)}"


def get_nano_banana_service(system_prompt: Optional[str] = None) -> NanoBananaService:
    """Factory function to create NanoBananaService instance."""
    return NanoBananaService(system_prompt=system_prompt)


# Default singleton instance (without system prompt)
nano_banana_service = NanoBananaService()
