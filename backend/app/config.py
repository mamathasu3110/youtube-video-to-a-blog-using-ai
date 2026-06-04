"""Application configuration loaded from environment variables."""

import logging

from functools import lru_cache

from typing import Optional



from pydantic_settings import BaseSettings, SettingsConfigDict





class Settings(BaseSettings):

    """Central settings for API, Ollama, optional cloud keys, and database."""



    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")



    # App

    log_level: str = "INFO"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = "sqlite+aiosqlite:///./data/jobs.db"



    # Provider switches (for future integrations)

    llm_provider: str = "ollama"

    transcript_provider: str = "captions"

    translation_provider: str = ""
    blog_output_language: str = "english"



    # Ollama

    ollama_base_url: str = "http://10.100.20.76:11434"

    ollama_model_fast: str = "llama3.1:8b"

    ollama_model_write: str = "llama3.1:8b"



    # OpenAI

    openai_api_key: Optional[str] = None

    openai_base_url: str = "https://api.openai.com/v1"

    openai_model_fast: str = "gpt-4o-mini"

    openai_model_write: str = "gpt-4o"

    whisper_model: str = "whisper-1"



    # Anthropic

    anthropic_api_key: Optional[str] = None

    anthropic_model_fast: str = "claude-3-5-haiku-20241022"

    anthropic_model_write: str = "claude-3-5-sonnet-20241022"



    # Gemini

    gemini_api_key: Optional[str] = None

    gemini_model_fast: str = "gemini-2.0-flash"

    gemini_model_write: str = "gemini-2.0-flash"



    # Groq

    groq_api_key: Optional[str] = None

    groq_model_fast: str = "llama-3.1-8b-instant"

    groq_model_write: str = "llama-3.3-70b-versatile"



    # Together

    together_api_key: Optional[str] = None

    together_model_fast: str = "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo"

    together_model_write: str = "meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo"



    # YouTube / transcription

    youtube_api_key: Optional[str] = None

    assemblyai_api_key: Optional[str] = None

    deepgram_api_key: Optional[str] = None

    deepgram_model: str = "nova-2"

    google_application_credentials: Optional[str] = None

    gcp_speech_language_code: str = "kn-IN"



    # Translation

    google_translate_api_key: Optional[str] = None

    deepl_api_key: Optional[str] = None

    azure_translator_key: Optional[str] = None

    azure_translator_region: str = "eastus"



    # CMS

    wordpress_site_url: Optional[str] = None

    wordpress_username: Optional[str] = None

    wordpress_app_password: Optional[str] = None

    ghost_admin_api_url: Optional[str] = None

    ghost_admin_api_key: Optional[str] = None



    # Proxy

    http_proxy: Optional[str] = None

    https_proxy: Optional[str] = None



    @property

    def cors_origin_list(self) -> list[str]:

        """Parse comma-separated CORS origins into a list."""

        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]





@lru_cache

def get_settings() -> Settings:
    """Return cached settings singleton."""
    settings = Settings()
    logging.getLogger(__name__).info(
        "Loaded settings llm_provider=%s",
        settings.llm_provider,
    )
    return settings





def setup_logging(level: str) -> None:

    """Configure root logger format and level."""

    logging.basicConfig(

        level=getattr(logging, level.upper(), logging.INFO),

        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",

    )


