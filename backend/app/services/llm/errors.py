"""Helpers to classify LLM API errors for user-facing messages."""
import json
import re
from typing import Optional


def is_non_retryable_api_error(exc: Exception) -> bool:
    """Return True for quota, auth, and billing errors that retries will not fix."""
    msg = str(exc).lower()
    markers = (
        "429",
        "too many requests",
        "quota",
        "resource_exhausted",
        "limit: 0",
        "invalid api key",
        "api key not valid",
        "permission denied",
        "401",
        "403",
        "insufficient_quota",
        "billing",
    )
    return any(m in msg for m in markers)


def format_api_error(provider: str, exc: Exception) -> str:
    """Build a short user-facing error from provider HTTP failures."""
    raw = str(exc)
    if "429" in raw or "quota" in raw.lower() or "resource_exhausted" in raw.lower():
        retry = _extract_retry_seconds(raw)
        hint = f" Retry in ~{retry}s." if retry else ""
        return (
            f"{provider}: API quota or rate limit exceeded.{hint} "
            "Check billing at the provider console, wait and retry, or set LLM_PROVIDER=ollama in .env."
        )
    if "401" in raw or "403" in raw or "api key" in raw.lower():
        return f"{provider}: invalid or unauthorized API key. Check GEMINI_API_KEY / OPENAI_API_KEY in .env."
    if len(raw) > 400:
        return f"{provider}: API error — {raw[:400]}..."
    return f"{provider}: {raw}"


def _extract_retry_seconds(text: str) -> Optional[int]:
    """Parse retry delay hint from provider error JSON text."""
    try:
        if "{" in text:
            blob = text[text.find("{") :]
            data = json.loads(blob)
            msg = data.get("error", {}).get("message", "")
            match = re.search(r"retry in (\d+)", msg, re.I)
            if match:
                return int(match.group(1))
    except (json.JSONDecodeError, ValueError):
        pass
    match = re.search(r"retry in (\d+)", text, re.I)
    if match:
        return int(match.group(1))
    return None
