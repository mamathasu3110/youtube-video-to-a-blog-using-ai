"""Agent that generates SEO-friendly blog titles."""
import logging

from app.agents.base import BaseAgent
from app.agents.prompts import language_system_prefix, looks_like_unwanted_script
from app.services.text_utils import truncate
from app.services.transcript_processor import is_generic_hallucinated_title

logger = logging.getLogger(__name__)

TITLE_SYSTEM = """You are an SEO copywriter. Return ONLY one valid JSON object:
{"titles": ["title 1", "title 2", "title 3", "title 4", "title 5"]}
Rules:
- Title MUST reflect the specific video topic from the outline and video title
- Do NOT write generic language-lesson titles (alphabet, grammar, vocabulary) unless the video is about learning a language
- 50-60 chars when possible, include primary keyword early, no clickbait"""

TITLE_LANGUAGE_RETRY = "All titles must be in English only. Regenerate the JSON."
TITLE_RELEVANCE_RETRY = (
    "Titles must match THIS specific video interview/topic. "
    "No generic Kannada/Tamil language course titles. Regenerate JSON."
)


class TitleAgent(BaseAgent):
    """Generates title candidates and picks the first."""

    async def run(
        self,
        *,
        outline: dict,
        video_title: str | None = None,
        model: str | None = None,
    ) -> str:
        """Return best title string from model candidates."""
        import json

        system = f"{language_system_prefix(self.settings)}\n\n{TITLE_SYSTEM}"
        user = (
            f"Video title (must influence blog title): {video_title or 'Unknown'}\n\n"
            f"Outline:\n{json.dumps(outline, indent=2)}"
        )
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        logger.info("TitleAgent starting")
        target = (self.settings.blog_output_language or "english").lower()

        for attempt in range(1, 4):
            data = await self.llm.chat_json(messages, model=model)
            titles = data.get("titles") or []
            if not titles:
                raise RuntimeError("TitleAgent returned no titles")
            title = str(titles[0]).strip()
            if looks_like_unwanted_script(title, target):
                logger.warning("TitleAgent attempt %d: wrong language title=%s", attempt, title[:40])
                messages = messages + [{"role": "user", "content": TITLE_LANGUAGE_RETRY}]
                continue
            if is_generic_hallucinated_title(title, video_title):
                logger.warning("TitleAgent attempt %d: generic hallucinated title=%s", attempt, title[:60])
                messages = messages + [{"role": "user", "content": TITLE_RELEVANCE_RETRY}]
                continue
            logger.info("TitleAgent selected title=%s", truncate(title, 80))
            return title

        raise RuntimeError(
            "TitleAgent could not produce an English title. "
            "Try OLLAMA_MODEL_FAST=llama3.1:8b instead of qwen2.5:7b in .env."
        )
