"""Prepare transcript text for LLM agents (digest, chunking)."""
import logging
import re

from app.config import Settings
from app.services.llm.base import LLMClient
from app.services.text_utils import chunk_text, truncate

logger = logging.getLogger(__name__)

ENGLISH_LANG_CODES = frozenset({"en", "en-us", "en-gb", "en-in"})
GENERIC_TITLE_PATTERNS = re.compile(
    r"kannada alphabet|kannada grammar|kannada vocabulary|learn kannada|"
    r"tamil alphabet|hindi grammar|language and culture",
    re.I,
)


def needs_english_digest(lang: str | None) -> bool:
    """Return True when transcript should be digested to English before blog agents."""
    if not lang:
        return False
    return lang.lower().split("-")[0] not in {"en"}


class TranscriptProcessor:
    """Map-reduce Kannada/other transcripts into English source for blog agents."""

    def __init__(self, llm: LLMClient, settings: Settings) -> None:
        self.llm = llm
        self.settings = settings

    async def to_english_digest(
        self,
        transcript: str,
        *,
        video_title: str | None,
        transcript_lang: str,
        model: str | None = None,
    ) -> str:
        """Summarize non-English transcript chunks into one English fact digest."""
        chunks = chunk_text(transcript, max_chars=4500, overlap=300)
        max_chunks = 8 if len(transcript) > 30000 else 5
        chunks = chunks[:max_chunks]
        logger.info(
            "TranscriptProcessor digest lang=%s chunks=%d/%d total_chars=%d",
            transcript_lang,
            len(chunks),
            len(chunks),
            len(transcript),
        )

        summaries: list[str] = []
        system = (
            "You summarize video transcript excerpts into English. "
            "Rules: preserve names, quotes, topics, and facts exactly as stated; "
            "do NOT invent content; do NOT write generic language-lesson material; "
            "output plain English bullet points only."
        )
        for idx, chunk in enumerate(chunks):
            user = (
                f"Video title: {video_title or 'Unknown'}\n"
                f"Transcript language: {transcript_lang}\n"
                f"Part {idx + 1}/{len(chunks)}:\n{chunk}"
            )
            part = await self.llm.chat(
                [{"role": "system", "content": system}, {"role": "user", "content": user}],
                model=model,
                temperature=0.2,
                timeout=420.0,
            )
            summaries.append(part.strip())
            logger.info("TranscriptProcessor chunk %d/%d summarized", idx + 1, len(chunks))

        combined = "\n\n".join(f"### Part {i + 1}\n{s}" for i, s in enumerate(summaries))
        if len(chunks) < len(chunk_text(transcript, max_chars=4500, overlap=300)):
            combined += (
                f"\n\n[Note: long video; digest covers first {len(chunks)} segments "
                f"of {len(transcript)} total transcript characters.]"
            )
        return combined


def is_generic_hallucinated_title(title: str, video_title: str | None) -> bool:
    """Detect SEO-generic titles unrelated to the video topic."""
    if GENERIC_TITLE_PATTERNS.search(title):
        return True
    if not video_title:
        return False
    vt = video_title.lower()
    if "interview" in vt or "reveal" in vt or "ft." in vt:
        if "alphabet" in title.lower() or "grammar" in title.lower():
            return True
    return False
