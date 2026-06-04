"""OpenAI-compatible chat API (OpenAI, Groq, Together)."""
import logging
from typing import Any, Optional

import httpx

from app.services.llm.base import LLMClient

logger = logging.getLogger(__name__)


class OpenAICompatibleProvider(LLMClient):
    """Provider using POST /v1/chat/completions."""

    def __init__(
        self,
        *,
        provider: str,
        api_key: str,
        base_url: str,
        model_fast: str,
        model_write: str,
    ) -> None:
        self.provider = provider
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model_fast = model_fast
        self.model_write = model_write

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
        """Call OpenAI-style chat completions endpoint."""
        use_model = model or self.model_fast
        payload: dict[str, Any] = {
            "model": use_model,
            "messages": messages,
            "temperature": temperature,
        }
        if json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "response", "schema": json_schema},
            }
        elif json_mode:
            payload["response_format"] = {"type": "json_object"}

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        logger.info("%s complete model=%s", self.provider, use_model)

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(f"{self.provider} API error: {exc.response.text}") from exc

        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"{self.provider} returned no choices")
        content = choices[0].get("message", {}).get("content", "")
        if not content or not str(content).strip():
            raise RuntimeError(f"{self.provider} returned empty response")
        return str(content).strip()
