"""Ollama LLM provider."""
import logging
from typing import Any, Optional

import httpx

from app.config import Settings
from app.services.llm.base import LLMClient

logger = logging.getLogger(__name__)


class OllamaProvider(LLMClient):
    """Ollama /api/chat provider."""

    provider = "ollama"

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model_fast = settings.ollama_model_fast
        self.model_write = settings.ollama_model_write

    async def complete(
        self,
        messages: list[dict[str, str]],
        *,
        model: Optional[str] = None,
        temperature: float = 0.4,
        timeout: float = 300.0,
        json_mode: bool = False,
        json_schema: Optional[dict[str, Any]] = None,
    ) -> str:
        """POST to Ollama chat API."""
        use_model = model or self.model_fast
        payload: dict[str, Any] = {
            "model": use_model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        if json_schema is not None:
            payload["format"] = json_schema
        elif json_mode:
            payload["format"] = "json"

        url = f"{self.base_url}/api/chat"
        logger.info("Ollama complete model=%s json=%s", use_model, json_mode or bool(json_schema))

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.ConnectError as exc:
            raise RuntimeError(
                f"Cannot connect to Ollama at {self.base_url}. Check OLLAMA_BASE_URL."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(f"Ollama API error: {exc.response.text}") from exc

        content = data.get("message", {}).get("content", "")
        if not content or not content.strip():
            raise RuntimeError("Ollama returned empty response")
        return content.strip()
