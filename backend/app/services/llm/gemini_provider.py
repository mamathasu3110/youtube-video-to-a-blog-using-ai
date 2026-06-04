"""Google Gemini LLM provider."""
import logging
from typing import Any, Optional

import httpx

from app.config import Settings
from app.services.llm.base import LLMClient

logger = logging.getLogger(__name__)


class GeminiProvider(LLMClient):
    """Google Generative Language API provider."""

    provider = "gemini"

    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")
        self.api_key = settings.gemini_api_key
        self.model_fast = settings.gemini_model_fast
        self.model_write = settings.gemini_model_write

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
        """POST to Gemini generateContent."""
        use_model = model or self.model_fast
        system_parts: list[str] = []
        contents: list[dict[str, Any]] = []

        for msg in messages:
            role = msg.get("role", "user")
            text = msg.get("content", "")
            if role == "system":
                system_parts.append(text)
                continue
            gemini_role = "model" if role == "assistant" else "user"
            contents.append({"role": gemini_role, "parts": [{"text": text}]})

        generation_config: dict[str, Any] = {"temperature": temperature}
        if json_mode or json_schema:
            generation_config["responseMimeType"] = "application/json"
            if json_schema:
                generation_config["responseSchema"] = json_schema

        payload: dict[str, Any] = {"contents": contents, "generationConfig": generation_config}
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{use_model}:generateContent?key={self.api_key}"
        )
        logger.info("Gemini complete model=%s", use_model)

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            body = exc.response.text
            if exc.response.status_code == 429:
                raise RuntimeError(
                    f"Gemini rate limit / quota exceeded (429). {body[:500]}"
                ) from exc
            raise RuntimeError(f"Gemini API error ({exc.response.status_code}): {body[:500]}") from exc

        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini returned no candidates")
        parts = candidates[0].get("content", {}).get("parts") or []
        text_parts = [p.get("text", "") for p in parts if p.get("text")]
        content = "".join(text_parts).strip()
        if not content:
            raise RuntimeError("Gemini returned empty response")
        return content
