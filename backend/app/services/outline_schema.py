"""JSON schema and normalization for blog outline responses."""
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

# Ollama structured output schema for OutlineAgent
OUTLINE_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "primary_keyword": {"type": "string"},
        "sections": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "bullets": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": ["title", "bullets"],
            },
        },
    },
    "required": ["summary", "primary_keyword", "sections"],
}

SECTION_LIST_KEYS = (
    "sections",
    "outline_sections",
    "blog_sections",
    "headings",
    "h2_sections",
    "topics",
    "chapters",
    "parts",
    "section_list",
)

OUTLINE_RETRY_SECTIONS = (
    "Your JSON was missing a non-empty 'sections' array. "
    "Return exactly this shape with 4-7 sections: "
    '{"summary":"...","primary_keyword":"...","sections":[{"title":"...","bullets":["..."]}]}'
)


def normalize_outline(raw: dict[str, Any], video_title: str | None = None) -> dict[str, Any] | None:
    """Map alternate LLM JSON shapes to canonical outline dict; None if unusable."""
    if not raw:
        return None

    merged = dict(raw)
    for wrap_key in ("outline", "blog_outline", "data", "result"):
        nested = merged.get(wrap_key)
        if isinstance(nested, dict):
            merged = {**merged, **nested}

    sections_raw = _find_sections_list(merged)
    if not sections_raw:
        logger.warning("normalize_outline: no section list in keys %s", list(merged.keys()))
        return None

    sections = _normalize_sections(sections_raw)
    if not sections:
        return None

    summary = _first_str(
        merged,
        "summary",
        "overview",
        "description",
        "abstract",
        "synopsis",
    )
    keyword = _first_str(
        merged,
        "primary_keyword",
        "keyword",
        "seo_keyword",
        "main_keyword",
        "focus_keyword",
    )
    if not keyword:
        keyword = _keyword_from_title(video_title)

    if not summary:
        summary = f"Blog post based on: {video_title or 'YouTube video'}"

    return {
        "summary": summary.strip(),
        "primary_keyword": keyword.strip(),
        "sections": sections,
    }


def build_fallback_outline(transcript: str, video_title: str | None) -> dict[str, Any]:
    """Build a minimal outline from transcript when the LLM schema fails."""
    title_base = (video_title or "Video").split("|")[0].strip()
    words = transcript.split()
    chunk = max(400, len(words) // 5) if words else 400

    sections: list[dict[str, Any]] = []
    for i in range(0, min(len(words), chunk * 6), chunk):
        part_words = words[i : i + chunk]
        if not part_words:
            continue
        excerpt = " ".join(part_words[:80])
        sections.append(
            {
                "title": f"Key insights — part {len(sections) + 1}",
                "bullets": [excerpt[:280]],
            }
        )

    if not sections:
        sections = [
            {
                "title": "Overview",
                "bullets": [transcript[:400] if transcript else "Main discussion from the video."],
            }
        ]

    logger.warning(
        "Using fallback outline with %d sections for title=%s",
        len(sections),
        title_base[:60],
    )
    return {
        "summary": f"Summary of {title_base}: " + (transcript[:350] + "..." if len(transcript) > 350 else transcript),
        "primary_keyword": _keyword_from_title(video_title),
        "sections": sections[:7],
    }


def _find_sections_list(data: dict[str, Any]) -> list[Any] | None:
    """Locate the first non-empty list that represents outline sections."""
    for key in SECTION_LIST_KEYS:
        val = data.get(key)
        if isinstance(val, list) and val:
            return val
    return None


def _normalize_sections(sections_raw: list[Any]) -> list[dict[str, Any]]:
    """Convert mixed section formats into title + bullets dicts."""
    out: list[dict[str, Any]] = []
    for idx, item in enumerate(sections_raw):
        if isinstance(item, str) and item.strip():
            out.append({"title": item.strip(), "bullets": []})
            continue
        if not isinstance(item, dict):
            continue

        title = _first_str(item, "title", "heading", "name", "h2", "section_title")
        if not title:
            title = f"Section {idx + 1}"

        bullets = item.get("bullets") or item.get("points") or item.get("key_points") or item.get("items")
        if bullets is None and item.get("content"):
            bullets = [str(item.get("content"))]
        if isinstance(bullets, str):
            bullets = [bullets]
        elif not isinstance(bullets, list):
            bullets = []

        clean_bullets = [str(b).strip() for b in bullets if str(b).strip()]
        out.append({"title": title.strip(), "bullets": clean_bullets})

    return out


def _first_str(data: dict[str, Any], *keys: str) -> str:
    """Return first non-empty string value for given keys."""
    for key in keys:
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _keyword_from_title(video_title: str | None) -> str:
    """Derive a simple keyword from video title."""
    if not video_title:
        return "youtube video"
    text = re.sub(r"[^\w\s|]", " ", video_title)
    part = text.split("|")[0].strip()
    words = part.split()[:4]
    return " ".join(words).lower() if words else "youtube video"
