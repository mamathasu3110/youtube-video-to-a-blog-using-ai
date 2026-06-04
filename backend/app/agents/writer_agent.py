"""Agent that writes blog body sections from outline and transcript."""
import json
import logging

from app.agents.base import BaseAgent
from app.agents.prompts import language_system_prefix, language_user_suffix
from app.services.text_utils import chunk_text, truncate

logger = logging.getLogger(__name__)

SECTION_SYSTEM = """You are a professional blog writer. Write ONE section in markdown.
Rules:
- Use the given H2 as ## heading (translate heading to English if needed)
- Write original prose (NOT a raw transcript paste)
- Only use facts from the source excerpt
- 2-4 short paragraphs, bullets if helpful
- Do not add a conclusion (another agent handles that)
Return ONLY the markdown section content starting with ##."""


class WriterAgent(BaseAgent):
    """Writes each outline section using relevant transcript chunks."""

    async def run(
        self,
        *,
        outline: dict,
        transcript: str,
        transcript_lang: str | None = None,
        model: str | None = None,
    ) -> str:
        """Generate full blog body by section."""
        chunks = chunk_text(transcript, max_chars=5500, overlap=350)
        sections = outline.get("sections") or []
        parts: list[str] = []
        system = f"{language_system_prefix(self.settings)}\n\n{SECTION_SYSTEM}"
        lang_note = language_user_suffix(self.settings, transcript_lang)

        for idx, section in enumerate(sections):
            title = section.get("title") or f"Section {idx + 1}"
            bullets = section.get("bullets") or []
            source = chunks[idx % len(chunks)] if chunks else transcript[:5500]

            user = (
                f"{lang_note}\n\n"
                f"Section title: {title}\n"
                f"Key points: {json.dumps(bullets)}\n\n"
                f"Source excerpt:\n{source}"
            )
            logger.info("WriterAgent section %d/%d title=%s", idx + 1, len(sections), title)
            md = await self.llm.chat(
                [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                model=model,
                temperature=0.5,
                timeout=420.0,
            )
            if not md.startswith("##"):
                md = f"## {title}\n\n{md}"
            parts.append(md.strip())

        body = "\n\n".join(parts)
        logger.info("WriterAgent completed body_chars=%d", len(body))
        return body
