"""Abstract LLM client interface used by all agents."""
import logging
from abc import ABC, abstractmethod
from typing import Any, Optional

from app.services.llm.errors import format_api_error, is_non_retryable_api_error
from app.services.llm.json_utils import JSON_RETRY_HINT, extract_json

logger = logging.getLogger(__name__)


class LLMClient(ABC):
    """Provider-agnostic chat + JSON interface."""

    provider: str
    model_fast: str
    model_write: str

    @abstractmethod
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
        """Run chat completion and return assistant text."""
        ...

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: Optional[str] = None,
        temperature: float = 0.4,
        timeout: float = 300.0,
        json_format: Optional[Any] = None,
    ) -> str:
        """Chat alias used by agents; maps json_format to provider options."""
        json_mode = json_format is not None
        schema = json_format if isinstance(json_format, dict) else None
        return await self.complete(
            messages,
            model=model,
            temperature=temperature,
            timeout=timeout,
            json_mode=json_mode,
            json_schema=schema,
        )

    async def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        model: Optional[str] = None,
        max_attempts: int = 3,
        schema: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Chat with JSON output, parse object, retry on failure."""
        last_error: Exception | None = None
        attempt_messages = list(messages)
        use_schema = schema

        for attempt in range(1, max_attempts + 1):
            try:
                raw = await self.complete(
                    attempt_messages,
                    model=model,
                    temperature=0.1 if attempt > 1 else 0.2,
                    json_mode=True,
                    json_schema=use_schema if attempt == 1 else None,
                )
                parsed = extract_json(raw)
                if not isinstance(parsed, dict):
                    raise RuntimeError("Expected JSON object from model but got another type")
                logger.info(
                    "%s JSON parsed successfully on attempt %d",
                    self.provider,
                    attempt,
                )
                return parsed
            except (RuntimeError, ValueError) as exc:
                last_error = exc
                if is_non_retryable_api_error(exc):
                    logger.error("%s non-retryable API error: %s", self.provider, exc)
                    raise RuntimeError(format_api_error(self.provider, exc)) from exc
                logger.warning(
                    "%s JSON parse failed attempt %d/%d: %s",
                    self.provider,
                    attempt,
                    max_attempts,
                    exc,
                )
                if attempt < max_attempts:
                    attempt_messages = attempt_messages + [
                        {"role": "user", "content": JSON_RETRY_HINT},
                    ]
                    if use_schema and attempt == 2:
                        use_schema = None
                        logger.info("%s: retry without JSON schema", self.provider)
                    continue

        raise RuntimeError(
            f"{self.provider}: model response did not contain valid JSON after retries. "
            "Try a larger model or shorten the transcript."
        ) from last_error
