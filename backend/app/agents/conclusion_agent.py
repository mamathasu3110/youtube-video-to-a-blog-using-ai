"""Agent that writes the blog conclusion."""
import logging

from app.agents.base import BaseAgent
from app.agents.prompts import language_system_prefix
from app.services.text_utils import truncate

logger = logging.getLogger(__name__)

CONCLUSION_SYSTEM = """You are a blog editor. Write a conclusion (1-2 paragraphs, no heading).
Summarize 3 key takeaways from the article, end with a soft CTA.
Use only ideas present in the article. Return plain text only, no markdown headings."""


class ConclusionAgent(BaseAgent):
    """Produces closing paragraph from full draft context."""

    async def run(
        self,
        *,
        title: str,
        body: str,
        outline: dict,
        model: str | None = None,
    ) -> str:
        """Generate conclusion text."""
        summary = outline.get("summary") or ""
        system = f"{language_system_prefix(self.settings)}\n\n{CONCLUSION_SYSTEM}"
        user = (
            f"Title: {title}\n"
            f"Summary: {summary}\n\n"
            f"Article:\n{truncate(body, 8000)}"
        )
        logger.info("ConclusionAgent starting")
        text = await self.llm.chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            model=model,
            temperature=0.4,
        )
        if not text.strip():
            raise RuntimeError("ConclusionAgent returned empty text")
        logger.info("ConclusionAgent completed chars=%d", len(text))
        return text.strip()
