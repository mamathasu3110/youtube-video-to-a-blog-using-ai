"""Shared JSON extraction and retry hints for LLM responses."""
import json
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

JSON_RETRY_HINT = (
    "Your last reply was not valid JSON. Reply with ONLY one JSON object. "
    "No markdown fences, no commentary, no text before or after the object."
)


def extract_json(text: str) -> Any:
    """Parse JSON from raw LLM output with repair fallbacks."""
    for idx, candidate in enumerate(_json_candidates(text)):
        repaired = _repair_json(candidate)
        try:
            return json.loads(repaired)
        except json.JSONDecodeError as exc:
            logger.debug("JSON candidate %d failed: %s", idx + 1, exc)

    preview = text[:400].replace("\n", " ")
    logger.error("JSON extraction failed. Response preview: %s", preview)
    raise RuntimeError("Model response did not contain valid JSON")


def _json_candidates(text: str) -> list[str]:
    """Build ordered list of strings that might contain JSON."""
    text = text.strip()
    out: list[str] = []

    def add(s: str) -> None:
        s = s.strip()
        if s and s not in out:
            out.append(s)

    add(text)
    for fence in re.finditer(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE):
        add(fence.group(1))
    for match in re.finditer(r"\{[\s\S]*\}", text):
        add(match.group(0))
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        add(text[start : end + 1])
    return out


def _repair_json(text: str) -> str:
    """Apply light fixes for common LLM JSON mistakes."""
    text = text.strip()
    text = text.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    text = re.sub(r",\s*}", "}", text)
    text = re.sub(r",\s*]", "]", text)
    return text
