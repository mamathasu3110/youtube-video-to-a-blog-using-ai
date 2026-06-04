"""REST API routes for blog conversion jobs."""
import asyncio
import logging
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query

from app.config import Settings
from app.db.database import JobStore
from app.models.schemas import (
    BlogArtifacts,
    CreateJobRequest,
    JobListResponse,
    JobResponse,
    JobStatus,
)
from app.services.job_manager import ACTIVE_STATUSES, get_job_manager
from app.services.llm.factory import SUPPORTED_PROVIDERS, create_llm_client
from app.services.pipeline import ConversionPipeline
from app.services.youtube import YouTubeService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["jobs"])

TERMINAL_STATUSES = frozenset(
    {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED}
)


def _parse_dt(value: str) -> datetime:
    """Parse ISO datetime from DB."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _to_response(row: dict) -> JobResponse:
    """Map DB row to JobResponse schema."""
    artifacts = None
    if row.get("artifacts"):
        artifacts = BlogArtifacts(**row["artifacts"])
    return JobResponse(
        id=row["id"],
        youtube_url=row["youtube_url"],
        video_id=row["video_id"],
        status=JobStatus(row["status"]),
        error_message=row.get("error_message"),
        video_title=row.get("video_title"),
        artifacts=artifacts,
        created_at=_parse_dt(row["created_at"]),
        updated_at=_parse_dt(row["updated_at"]),
    )


def create_jobs_router(store: JobStore, settings: Settings) -> APIRouter:
    """Build router with injected dependencies."""
    youtube = YouTubeService()
    pipeline = ConversionPipeline(settings, store)
    job_manager = get_job_manager()

    @router.get("/health")
    async def health() -> dict:
        """Liveness check and active LLM provider info."""
        try:
            llm = create_llm_client(settings)
            return {
                "status": "ok",
                "llm_provider": llm.provider,
                "llm_model_fast": llm.model_fast,
                "llm_model_write": llm.model_write,
                "supported_providers": list(SUPPORTED_PROVIDERS),
                "running_jobs": len(job_manager.running_job_ids()),
            }
        except ValueError as exc:
            logger.error("Health check LLM misconfigured: %s", exc)
            return {
                "status": "error",
                "llm_provider": settings.llm_provider,
                "detail": str(exc),
                "supported_providers": list(SUPPORTED_PROVIDERS),
            }

    @router.post("/jobs", response_model=JobResponse, status_code=201)
    async def create_job(body: CreateJobRequest) -> JobResponse:
        """Create job and start background conversion."""
        try:
            video_id = youtube.extract_video_id(body.youtube_url)
        except ValueError as exc:
            logger.warning("Invalid YouTube URL: %s", exc)
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        row = await store.create_job(body.youtube_url.strip(), video_id)
        job_id = row["id"]
        task = asyncio.create_task(_run_pipeline_safe(pipeline, job_id, store))
        job_manager.register(job_id, task)
        logger.info("Job queued job_id=%s video_id=%s", job_id, video_id)
        return _to_response(row)

    @router.get("/jobs", response_model=JobListResponse)
    async def list_jobs(
        limit: int = Query(50, ge=1, le=100),
        offset: int = Query(0, ge=0),
    ) -> JobListResponse:
        """List conversion jobs."""
        rows, total = await store.list_jobs(limit=limit, offset=offset)
        return JobListResponse(jobs=[_to_response(r) for r in rows], total=total)

    @router.get("/jobs/{job_id}", response_model=JobResponse)
    async def get_job(job_id: str) -> JobResponse:
        """Get single job by id."""
        row = await store.get_job(job_id)
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")
        return _to_response(row)

    @router.post("/jobs/{job_id}/cancel", response_model=JobResponse)
    async def cancel_job(job_id: str) -> JobResponse:
        """Cancel a running or pending job."""
        row = await store.get_job(job_id)
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")

        status = JobStatus(row["status"])
        if status in TERMINAL_STATUSES:
            return _to_response(row)

        job_manager.request_cancel(job_id)
        updated = await store.update_job(
            job_id,
            status=JobStatus.CANCELLED,
            error_message="Cancelled by user",
        )
        logger.info("Job cancelled job_id=%s", job_id)
        return _to_response(updated or row)

    @router.post("/jobs/cancel-all")
    async def cancel_all_jobs() -> dict:
        """Cancel every in-progress job."""
        active_rows = await store.list_active_jobs()
        for row in active_rows:
            jid = row["id"]
            job_manager.request_cancel(jid)
            await store.update_job(
                jid,
                status=JobStatus.CANCELLED,
                error_message="Cancelled by user",
            )
        logger.info("Cancelled all active jobs count=%d", len(active_rows))
        return {"cancelled": len(active_rows)}

    @router.delete("/jobs", status_code=200)
    async def clear_all_jobs() -> dict:
        """Cancel running tasks and delete all job records."""
        job_manager.cancel_all_tasks()
        active_rows = await store.list_active_jobs()
        for row in active_rows:
            await store.update_job(
                row["id"],
                status=JobStatus.CANCELLED,
                error_message="Cancelled by user",
            )
        deleted = await store.delete_all_jobs()
        logger.info("Cleared all jobs deleted=%d", deleted)
        return {"deleted": deleted, "cancelled": len(active_rows)}

    @router.delete("/jobs/{job_id}", status_code=204)
    async def delete_job(job_id: str) -> None:
        """Cancel if running, then delete a single job."""
        row = await store.get_job(job_id)
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")

        if JobStatus(row["status"]) not in TERMINAL_STATUSES:
            job_manager.request_cancel(job_id)

        if not await store.delete_job(job_id):
            raise HTTPException(status_code=404, detail="Job not found")
        logger.info("Deleted job %s", job_id)

    return router


async def _run_pipeline_safe(
    pipeline: ConversionPipeline,
    job_id: str,
    store: JobStore,
) -> None:
    """Run pipeline with cleanup and cancellation handling."""
    job_manager = get_job_manager()
    try:
        await pipeline.run_job(job_id)
    except asyncio.CancelledError:
        logger.info("Task cancelled job_id=%s", job_id)
        row = await store.get_job(job_id)
        if row and row.get("status") not in {JobStatus.CANCELLED.value, JobStatus.COMPLETED.value}:
            await store.update_job(
                job_id,
                status=JobStatus.CANCELLED,
                error_message="Cancelled by user",
            )
    except Exception as exc:
        logger.exception("Unhandled pipeline error job_id=%s: %s", job_id, exc)
    finally:
        job_manager.unregister(job_id)
