"""YouTube URL parsing and transcript extraction."""
import logging
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Optional
from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    CouldNotRetrieveTranscript,
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

logger = logging.getLogger(__name__)

VIDEO_ID_PATTERNS = [
    re.compile(r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([a-zA-Z0-9_-]{11})"),
    re.compile(r"^([a-zA-Z0-9_-]{11})$"),
]

DEFAULT_LANGUAGES = ["en", "en-US", "en-GB", "kn", "kn-IN", "ta", "ta-IN", "hi", "hi-IN"]


@dataclass
class VideoTranscript:
    """Transcript payload with optional video title from oEmbed."""

    video_id: str
    text: str
    segments: list[dict]
    language: str
    video_title: Optional[str] = None


class YouTubeService:
    """Extract video IDs and captions from YouTube."""

    def __init__(self) -> None:
        """Create API client (one instance per service; not shared across threads)."""
        self._api = YouTubeTranscriptApi()

    def extract_video_id(self, url: str) -> str:
        """Parse video id from URL or bare id; raise ValueError if invalid."""
        url = url.strip()
        for pattern in VIDEO_ID_PATTERNS:
            match = pattern.search(url)
            if match:
                return match.group(1)

        parsed = urlparse(url)
        if parsed.hostname and "youtube" in parsed.hostname:
            qs = parse_qs(parsed.query)
            if "v" in qs and qs["v"]:
                vid = qs["v"][0]
                if len(vid) == 11:
                    return vid

        raise ValueError(f"Could not extract YouTube video ID from: {url}")

    def fetch_transcript(self, video_id: str, languages: Optional[list[str]] = None) -> VideoTranscript:
        """Fetch captions via youtube-transcript-api v1.x (InnerTube API)."""
        langs = languages or DEFAULT_LANGUAGES
        logger.info("Fetching transcript for video_id=%s languages=%s", video_id, langs)

        last_error: Exception | None = None
        max_attempts = 3

        for attempt in range(1, max_attempts + 1):
            try:
                return self._fetch_transcript_once(video_id, langs)
            except (NoTranscriptFound, TranscriptsDisabled) as exc:
                logger.error("No transcript for video_id=%s: %s", video_id, exc)
                raise ValueError(
                    "No captions available for this video. Enable captions on YouTube or add ASR later."
                ) from exc
            except VideoUnavailable as exc:
                logger.error("Video unavailable video_id=%s: %s", video_id, exc)
                raise ValueError("Video is unavailable or private") from exc
            except (CouldNotRetrieveTranscript, ET.ParseError, ValueError) as exc:
                last_error = exc
                if attempt < max_attempts and self._is_retryable_transcript_error(exc):
                    wait = attempt * 1.5
                    logger.warning(
                        "Transcript fetch retry video_id=%s attempt=%d/%d wait=%.1fs error=%s",
                        video_id,
                        attempt,
                        max_attempts,
                        wait,
                        exc,
                    )
                    time.sleep(wait)
                    continue
                break
            except Exception as exc:
                last_error = exc
                if attempt < max_attempts and self._is_retryable_transcript_error(exc):
                    wait = attempt * 1.5
                    logger.warning(
                        "Transcript fetch retry video_id=%s attempt=%d/%d: %s",
                        video_id,
                        attempt,
                        max_attempts,
                        exc,
                    )
                    time.sleep(wait)
                    continue
                break

        logger.error("Transcript fetch failed video_id=%s: %s", video_id, last_error)
        msg = str(last_error) if last_error else "Unknown error"
        if "no element found" in msg.lower():
            msg = (
                "YouTube returned an empty caption response. "
                "Retry in a moment or confirm captions exist for this video."
            )
        raise ValueError(f"Failed to fetch transcript: {msg}") from last_error

    def _fetch_transcript_once(self, video_id: str, langs: list[str]) -> VideoTranscript:
        """Single attempt to load transcript using v1 API."""
        try:
            fetched = self._api.fetch(video_id, languages=langs)
            return self._to_video_transcript(video_id, fetched, fetched.language_code)
        except NoTranscriptFound:
            logger.info("Direct fetch missed, trying transcript list for video_id=%s", video_id)

        transcript_list = self._api.list(video_id)
        transcript = None
        used_lang = langs[0]

        for lang in langs:
            try:
                transcript = transcript_list.find_transcript([lang])
                used_lang = lang
                break
            except Exception:
                continue

        if transcript is None:
            try:
                transcript = transcript_list.find_generated_transcript(["en"] + langs)
                used_lang = "en"
            except Exception:
                manual = list(transcript_list)
                if not manual:
                    raise NoTranscriptFound(video_id)
                transcript = manual[0]
                used_lang = transcript.language_code

        fetched = transcript.fetch()
        return self._to_video_transcript(video_id, fetched, used_lang)

    def _to_video_transcript(self, video_id: str, fetched, language: str) -> VideoTranscript:
        """Map FetchedTranscript to VideoTranscript."""
        raw = fetched.to_raw_data()
        segments = [
            {"start": s["start"], "duration": s["duration"], "text": s["text"]}
            for s in raw
        ]
        full_text = " ".join(s["text"].strip() for s in raw)

        if not full_text.strip():
            raise ValueError("Transcript is empty for this video")

        logger.info(
            "Transcript fetched video_id=%s lang=%s chars=%d segments=%d",
            video_id,
            language,
            len(full_text),
            len(segments),
        )
        return VideoTranscript(
            video_id=video_id,
            text=full_text,
            segments=segments,
            language=language,
        )

    @staticmethod
    def _is_retryable_transcript_error(exc: Exception) -> bool:
        """Return True when empty XML or transient fetch errors may succeed on retry."""
        msg = str(exc).lower()
        return (
            isinstance(exc, ET.ParseError)
            or "no element found" in msg
            or "could not retrieve" in msg
            or "empty" in msg
        )

    async def fetch_video_title(self, video_id: str) -> Optional[str]:
        """Fetch title via YouTube oEmbed (no API key required)."""
        import httpx

        url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                data = resp.json()
                title = data.get("title")
                logger.info("oEmbed title for %s: %s", video_id, title)
                return title
        except Exception as exc:
            logger.warning("Could not fetch oEmbed title for %s: %s", video_id, exc)
            return None
