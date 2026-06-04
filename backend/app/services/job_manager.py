"""In-memory tracking of running jobs and cancellation requests."""
import asyncio
import logging
from typing import Optional

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = frozenset({"pending", "fetching", "transcribing", "generating"})


class JobCancelledError(Exception):
    """Raised when a job is cancelled by the user."""


class JobManager:
    """Tracks asyncio tasks and cancellation flags per job id."""

    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}
        self._cancelled: set[str] = set()

    def register(self, job_id: str, task: asyncio.Task) -> None:
        """Register a running pipeline task."""
        self._tasks[job_id] = task
        self._cancelled.discard(job_id)
        logger.info("Registered running task job_id=%s", job_id)

    def unregister(self, job_id: str) -> None:
        """Remove task registration after completion."""
        self._tasks.pop(job_id, None)
        self._cancelled.discard(job_id)

    def request_cancel(self, job_id: str) -> None:
        """Mark job cancelled and cancel asyncio task if running."""
        self._cancelled.add(job_id)
        task = self._tasks.get(job_id)
        if task and not task.done():
            task.cancel()
            logger.info("Cancelled asyncio task job_id=%s", job_id)
        else:
            logger.info("Cancel requested job_id=%s (no active task)", job_id)

    def is_cancelled(self, job_id: str) -> bool:
        """Return True if cancel was requested for this job."""
        return job_id in self._cancelled

    def cancel_all_tasks(self) -> None:
        """Request cancel for every registered task."""
        for job_id in list(self._tasks.keys()):
            self.request_cancel(job_id)

    def running_job_ids(self) -> list[str]:
        """Return ids of jobs with incomplete tasks."""
        return [jid for jid, t in self._tasks.items() if not t.done()]


_manager: Optional[JobManager] = None


def get_job_manager() -> JobManager:
    """Return singleton job manager."""
    global _manager
    if _manager is None:
        _manager = JobManager()
    return _manager
