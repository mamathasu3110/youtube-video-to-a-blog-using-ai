"""Backward-compatible shim — use create_llm_client() instead."""
from app.config import Settings
from app.services.llm.base import LLMClient
from app.services.llm.factory import create_llm_client


def OllamaClient(settings: Settings) -> LLMClient:
    """Return configured LLM client (not Ollama-only despite the name)."""
    return create_llm_client(settings)
