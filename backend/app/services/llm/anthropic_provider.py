"""Anthropic Claude LLM provider."""
import logging
from typing import Any, Optional

import httpx

from app.config import Settings
from app.services.llm.base import LLMClient

logger = logging.getLogger(__name__)


class AnthropicProvider(LLMClient):
    """Anthropic Messages API provider."""

    provider = "anthropic"

    def __init__(self, settings: Settings) -> None:
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required when LLM_PROVIDER=anthropic")
        self.api_key = settings.anthropic_api_key
        self.model_fast = settings.anthropic_model_fast
        self.model_write = settings.anthropic_model_write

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
        """POST to Anthropic messages API."""
        use_model = model or self.model_fast
        system_parts: list[str] = []
        api_messages: list[dict[str, str]] = []

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                system_parts.append(content)
                continue
            api_messages.append({"role": role if role != "assistant" else "assistant", "content": content})

        if json_mode or json_schema:
            system_parts.append("Respond with ONLY valid JSON. No markdown fences or extra text.")

        payload: dict[str, Any] = {
            "model": use_model,
            "max_tokens": 8192,
            "temperature": temperature,
            "messages": api_messages,
        }
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)

        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        logger.info("Anthropic complete model=%s", use_model)

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(f"Anthropic API error: {exc.response.text}") from exc

        blocks = data.get("content") or []
        text_parts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
        content = "".join(text_parts).strip()
        if not content:
            raise RuntimeError("Anthropic returned empty response")
        return content
