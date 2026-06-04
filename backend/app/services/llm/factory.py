"""Factory to build LLM client from LLM_PROVIDER env."""
import logging

from app.config import Settings
from app.services.llm.anthropic_provider import AnthropicProvider
from app.services.llm.base import LLMClient
from app.services.llm.gemini_provider import GeminiProvider
from app.services.llm.ollama_provider import OllamaProvider
from app.services.llm.openai_compatible_provider import OpenAICompatibleProvider

logger = logging.getLogger(__name__)

SUPPORTED_PROVIDERS = ("ollama", "openai", "anthropic", "gemini", "groq", "together")


def create_llm_client(settings: Settings) -> LLMClient:
    """Instantiate LLM client for the configured provider."""
    provider = (settings.llm_provider or "ollama").lower().strip()
    logger.info("Creating LLM client for provider=%s", provider)

    if provider == "ollama":
        return OllamaProvider(settings)

    if provider == "openai":
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai")
        return OpenAICompatibleProvider(
            provider="openai",
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            model_fast=settings.openai_model_fast,
            model_write=settings.openai_model_write,
        )

    if provider == "groq":
        if not settings.groq_api_key:
            raise ValueError("GROQ_API_KEY is required when LLM_PROVIDER=groq")
        return OpenAICompatibleProvider(
            provider="groq",
            api_key=settings.groq_api_key,
            base_url="https://api.groq.com/openai/v1",
            model_fast=settings.groq_model_fast,
            model_write=settings.groq_model_write,
        )

    if provider == "together":
        if not settings.together_api_key:
            raise ValueError("TOGETHER_API_KEY is required when LLM_PROVIDER=together")
        return OpenAICompatibleProvider(
            provider="together",
            api_key=settings.together_api_key,
            base_url="https://api.together.xyz/v1",
            model_fast=settings.together_model_fast,
            model_write=settings.together_model_write,
        )

    if provider == "anthropic":
        return AnthropicProvider(settings)

    if provider == "gemini":
        return GeminiProvider(settings)

    raise ValueError(
        f"Unsupported LLM_PROVIDER='{provider}'. "
        f"Use one of: {', '.join(SUPPORTED_PROVIDERS)}"
    )
