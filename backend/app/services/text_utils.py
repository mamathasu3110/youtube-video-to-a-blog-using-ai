"""Text chunking and markdown assembly helpers."""
import logging
import re
from typing import List

logger = logging.getLogger(__name__)


def chunk_text(text: str, max_chars: int = 6000, overlap: int = 400) -> List[str]:
    """Split long transcript into overlapping chunks for LLM context."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return [text]

    chunks: List[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            break_at = text.rfind(" ", start, end)
            if break_at > start + max_chars // 2:
                end = break_at
        chunks.append(text[start:end].strip())
        start = max(end - overlap, end)
        if start >= len(text):
            break

    logger.info("Chunked text into %d parts (max_chars=%d)", len(chunks), max_chars)
    return chunks


def truncate(text: str, max_chars: int) -> str:
    """Truncate text with ellipsis when over limit."""
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + "..."


def build_markdown(
    title: str,
    meta_description: str,
    description: str,
    content: str,
    conclusion: str,
    youtube_url: str,
    video_title: str | None,
) -> str:
    """Assemble final blog markdown with YAML frontmatter."""
    source_title = video_title or "YouTube Video"
    lines = [
        "---",
        f'title: "{_escape_yaml(title)}"',
        f'description: "{_escape_yaml(meta_description)}"',
        f'source: "{youtube_url}"',
        f'source_title: "{_escape_yaml(source_title)}"',
        "---",
        "",
        f"# {title}",
        "",
        f"> {description}",
        "",
        content.strip(),
        "",
        "## Conclusion",
        "",
        conclusion.strip(),
        "",
    ]
    return "\n".join(lines)


def _escape_yaml(value: str) -> str:
    """Escape double quotes for YAML frontmatter strings."""
    return value.replace('"', '\\"').replace("\n", " ")
