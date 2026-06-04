"""Agent for meta description and intro blurb."""
import logging

from app.agents.base import BaseAgent
from app.agents.prompts import language_system_prefix

logger = logging.getLogger(__name__)

DESC_SYSTEM = """You are an SEO copywriter. Return ONLY one valid JSON object:
{
  "meta_description": "150-160 char SERP description",
  "intro_blurb": "2-3 engaging sentences for blog intro"
}
Base content only on the provided outline. No invented facts. No markdown."""


class DescriptionAgent(BaseAgent):
    """Generates meta description and intro blurb."""

    async def run(self, *, outline: dict, title: str, model: str | None = None) -> dict[str, str]:
        """Return meta_description and intro_blurb."""
        import json

        system = f"{language_system_prefix(self.settings)}\n\n{DESC_SYSTEM}"
        user = f"Blog title: {title}\n\nOutline:\n{json.dumps(outline, indent=2)}"
        logger.info("DescriptionAgent starting")
        data = await self.llm.chat_json(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            model=model,
        )
        meta = (data.get("meta_description") or "").strip()
        intro = (data.get("intro_blurb") or "").strip()
        if not meta or not intro:
            raise RuntimeError("DescriptionAgent returned incomplete descriptions")
        logger.info("DescriptionAgent completed meta_len=%d", len(meta))
        return {"meta_description": meta, "intro_blurb": intro}
