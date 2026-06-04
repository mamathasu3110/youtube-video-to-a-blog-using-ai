"""Agent that builds blog outline from transcript and metadata."""
import json
import logging
from typing import Any

from app.agents.base import BaseAgent
from app.agents.prompts import language_system_prefix, language_user_suffix, looks_like_unwanted_script
from app.services.llm.errors import is_non_retryable_api_error
from app.services.outline_schema import (
    OUTLINE_JSON_SCHEMA,
    OUTLINE_RETRY_SECTIONS,
    build_fallback_outline,
    normalize_outline,
)
from app.services.text_utils import truncate

logger = logging.getLogger(__name__)

OUTLINE_SYSTEM = """You are a content strategist. Create a blog outline from a YouTube video.
The input is either an English transcript or an English digest of a foreign-language video.
Respond with ONE JSON object matching the required schema exactly.
Required keys: summary (string), primary_keyword (string), sections (array of 4-7 objects).
Each section object MUST have: title (string), bullets (array of strings).
Rules:
- Outline MUST match the specific video title and topics discussed (interview, recipe, news, etc.)
- Do NOT produce generic language-learning or alphabet/grammar content unless the video is literally about that
- Do not invent facts not supported by the source text
- Section titles in English"""

MIN_OUTLINE_SECTIONS = 3

LANGUAGE_RETRY = (
    "Your previous response used the wrong language (non-English). "
    "Regenerate the JSON with ALL string values in English only."
)


class OutlineAgent(BaseAgent):
    """Produces JSON outline for downstream writers."""

    async def run(
        self,
        *,
        transcript: str,
        video_title: str | None,
        transcript_lang: str | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        """Generate outline JSON from transcript excerpt with normalize + fallback."""
        lang_note = language_user_suffix(self.settings, transcript_lang)
        user = (
            f"Video title: {video_title or 'Unknown'}\n\n"
            f"{lang_note}\n\n"
            f"Transcript:\n{truncate(transcript, 10000)}"
        )
        system = f"{language_system_prefix(self.settings)}\n\n{OUTLINE_SYSTEM}"
        logger.info("OutlineAgent starting transcript_lang=%s", transcript_lang)
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]

        outline = await self._fetch_outline(messages, model, video_title, transcript)
        logger.info("OutlineAgent completed sections=%d", len(outline["sections"]))
        return outline

    def _outline_has_wrong_language(self, outline: dict[str, Any]) -> bool:
        """Return True if outline text is not in the configured output language."""
        target = (self.settings.blog_output_language or "english").lower()
        parts = [outline.get("summary", ""), outline.get("primary_keyword", "")]
        for sec in outline.get("sections") or []:
            parts.append(sec.get("title", ""))
            parts.extend(sec.get("bullets") or [])
        blob = " ".join(str(p) for p in parts)
        return looks_like_unwanted_script(blob, target)

    async def _fetch_outline(
        self,
        messages: list[dict[str, str]],
        model: str | None,
        video_title: str | None,
        transcript: str,
    ) -> dict[str, Any]:
        """Try LLM with schema, retries, then deterministic fallback."""
        last_keys: list[str] = []

        for attempt in range(1, 4):
            try:
                raw = await self.llm.chat_json(
                    messages,
                    model=model,
                    max_attempts=2,
                    schema=OUTLINE_JSON_SCHEMA if attempt == 1 else None,
                )
                last_keys = list(raw.keys())
                normalized = normalize_outline(raw, video_title)
                if normalized and normalized.get("sections"):
                    if len(normalized["sections"]) < MIN_OUTLINE_SECTIONS:
                        logger.warning(
                            "OutlineAgent attempt %d: too few sections=%d",
                            attempt,
                            len(normalized["sections"]),
                        )
                        messages = messages + [
                            {"role": "user", "content": OUTLINE_RETRY_SECTIONS},
                        ]
                        continue
                    if self._outline_has_wrong_language(normalized):
                        logger.warning("OutlineAgent attempt %d: wrong language detected", attempt)
                        messages = messages + [{"role": "user", "content": LANGUAGE_RETRY}]
                        continue
                    if attempt > 1:
                        logger.info("OutlineAgent succeeded on attempt %d", attempt)
                    return normalized

                logger.warning(
                    "OutlineAgent attempt %d: invalid shape keys=%s",
                    attempt,
                    last_keys,
                )
                messages = messages + [
                    {"role": "user", "content": OUTLINE_RETRY_SECTIONS},
                    {
                        "role": "user",
                        "content": f"Detected keys: {json.dumps(last_keys)}. Fix the JSON.",
                    },
                ]
            except RuntimeError as exc:
                logger.warning("OutlineAgent attempt %d failed: %s", attempt, exc)
                if is_non_retryable_api_error(exc):
                    logger.error("OutlineAgent aborting: non-retryable API error")
                    raise
                if attempt < 3:
                    messages = messages + [{"role": "user", "content": OUTLINE_RETRY_SECTIONS}]
                    continue
                break

        return build_fallback_outline(transcript, video_title)
