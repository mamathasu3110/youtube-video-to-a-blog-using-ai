"""Agent that lightly polishes the assembled blog body."""
import logging

from app.agents.base import BaseAgent
from app.agents.prompts import language_system_prefix
from app.services.text_utils import truncate

logger = logging.getLogger(__name__)

EDITOR_SYSTEM = """You are a copy editor. Improve clarity and flow of the blog BODY markdown only.
Do not change facts. Do not add new facts. Keep all ## headings.
Return ONLY the edited markdown body (no frontmatter, no conclusion)."""


class EditorAgent(BaseAgent):
    """Optional polish pass on blog body."""

    async def run(self, *, body: str, model: str | None = None) -> str:
        """Return edited body or original on failure."""
        if len(body) < 100:
            return body
        system = f"{language_system_prefix(self.settings)}\n\n{EDITOR_SYSTEM}"
        logger.info("EditorAgent starting body_chars=%d", len(body))
        try:
            edited = await self.llm.chat(
                [
                    {"role": "system", "content": system},
                    {"role": "user", "content": truncate(body, 14000)},
                ],
                model=model,
                temperature=0.3,
                timeout=420.0,
            )
            if edited.strip():
                logger.info("EditorAgent completed")
                return edited.strip()
        except Exception as exc:
            logger.warning("EditorAgent skipped due to error: %s", exc)
        return body
