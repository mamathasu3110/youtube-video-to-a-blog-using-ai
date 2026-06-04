"""FastAPI application entrypoint."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import create_jobs_router
from app.config import get_settings, setup_logging
from app.db.database import JobStore
from app.services.llm.factory import create_llm_client

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Factory for FastAPI app with CORS and routes."""
    settings = get_settings()
    setup_logging(settings.log_level)
    store = JobStore()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        """Initialize DB on startup."""
        await store.init()
        application.state.job_store = store
        llm = create_llm_client(settings)
        application.state.llm = llm
        logger.info(
            "Application started llm_provider=%s model_fast=%s model_write=%s",
            llm.provider,
            llm.model_fast,
            llm.model_write,
        )
        yield
        logger.info("Application shutdown")

    application = FastAPI(
        title="YouTube to Blog API",
        description="AI agent pipeline converting YouTube videos to blog posts",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(create_jobs_router(store, settings))
    return application


app = create_app()
