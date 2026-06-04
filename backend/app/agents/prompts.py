"""Shared language rules injected into every agent prompt."""
from app.config import Settings

ENGLISH_RULE = """CRITICAL LANGUAGE RULE: Write ONLY in English (Latin alphabet).
- Never use Chinese, Japanese, Korean, Hindi, Kannada, or Tamil script in your output.
- If the source transcript is in another language, translate ideas into English prose.
- Section titles, titles, bullets, and body text must all be English."""


def output_language_label(settings: Settings) -> str:
    """Return human-readable output language name from settings."""
    lang = (settings.blog_output_language or "english").strip().lower()
    labels = {
        "english": "English",
        "en": "English",
        "hindi": "Hindi",
        "hi": "Hindi",
        "kannada": "Kannada",
        "kn": "Kannada",
        "tamil": "Tamil",
        "ta": "Tamil",
    }
    return labels.get(lang, lang.capitalize())


def language_system_prefix(settings: Settings) -> str:
    """Build system-prompt prefix for the configured blog output language."""
    label = output_language_label(settings)
    if label == "English":
        return ENGLISH_RULE
    return (
        f"CRITICAL LANGUAGE RULE: Write ONLY in {label}. "
        f"Do not mix in other languages unless quoting a proper noun."
    )


def language_user_suffix(settings: Settings, transcript_lang: str | None = None) -> str:
    """User-message reminder with optional detected transcript language."""
    label = output_language_label(settings)
    base = f"Output language: {label} only."
    if transcript_lang and transcript_lang not in ("en", "en-US", "en-GB"):
        base += f" Source transcript language code: {transcript_lang}. Still write the blog in {label}."
    return base


def looks_like_unwanted_script(text: str, target_language: str = "english") -> bool:
    """Detect CJK output when English was requested."""
    if not text or target_language.lower() not in ("english", "en"):
        return False
    cjk = sum(1 for c in text if "\u4e00" <= c <= "\u9fff" or "\u3040" <= c <= "\u30ff")
    letters = sum(1 for c in text if c.isalpha())
    if letters == 0:
        return cjk > 0
    return cjk / letters > 0.15
