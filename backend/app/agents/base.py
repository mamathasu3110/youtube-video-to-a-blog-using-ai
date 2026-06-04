"""Base helpers for LLM-backed content agents."""
import logging
from abc import ABC, abstractmethod

from app.config import Settings
from app.services.llm.base import LLMClient

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Abstract agent with shared LLM client and language settings."""

    def __init__(self, llm: LLMClient, settings: Settings) -> None:
        self.llm = llm
        self.settings = settings

    @abstractmethod
    async def run(self, **kwargs):
        """Execute agent task and return structured output."""
        ...
