"""SQLite persistence for conversion jobs."""
import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import aiosqlite

from app.models.schemas import BlogArtifacts, JobStatus

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).resolve().parents[2] / "data" / "jobs.db"


def _utc_now() -> str:
    """Return current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()


class JobStore:
    """Async SQLite store for job records and artifacts."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path

    async def init(self) -> None:
        """Create database directory and jobs table if missing."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    youtube_url TEXT NOT NULL,
                    video_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    video_title TEXT,
                    artifacts_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            await db.commit()
        logger.info("Job database initialized at %s", self.db_path)

    async def create_job(self, youtube_url: str, video_id: str) -> dict[str, Any]:
        """Insert a new pending job and return the row dict."""
        job_id = str(uuid.uuid4())
        now = _utc_now()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO jobs (id, youtube_url, video_id, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (job_id, youtube_url, video_id, JobStatus.PENDING.value, now, now),
            )
            await db.commit()
        logger.info("Created job %s for video %s", job_id, video_id)
        return await self.get_job(job_id)

    async def get_job(self, job_id: str) -> Optional[dict[str, Any]]:
        """Fetch a single job by id."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)) as cursor:
                row = await cursor.fetchone()
        if not row:
            return None
        return self._row_to_dict(row)

    async def list_jobs(self, limit: int = 50, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
        """Return jobs newest-first and total count."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT COUNT(*) FROM jobs") as cursor:
                total = (await cursor.fetchone())[0]
            async with db.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ) as cursor:
                rows = await cursor.fetchall()
        return [self._row_to_dict(r) for r in rows], total

    async def list_active_jobs(self) -> list[dict[str, Any]]:
        """Return jobs that are still in progress."""
        active = tuple(
            s.value
            for s in (
                JobStatus.PENDING,
                JobStatus.FETCHING,
                JobStatus.TRANSCRIBING,
                JobStatus.GENERATING,
            )
        )
        placeholders = ",".join("?" * len(active))
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                f"SELECT * FROM jobs WHERE status IN ({placeholders}) ORDER BY created_at DESC",
                active,
            ) as cursor:
                rows = await cursor.fetchall()
        return [self._row_to_dict(r) for r in rows]

    async def delete_all_jobs(self) -> int:
        """Delete every job record; return count removed."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT COUNT(*) FROM jobs") as cursor:
                count = (await cursor.fetchone())[0]
            await db.execute("DELETE FROM jobs")
            await db.commit()
        logger.info("Deleted all jobs count=%d", count)
        return count

    async def delete_job(self, job_id: str) -> bool:
        """Delete one job; return False if not found."""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            await db.commit()
            return cursor.rowcount > 0

    async def update_job(
        self,
        job_id: str,
        *,
        status: Optional[JobStatus] = None,
        error_message: Optional[str] = None,
        video_title: Optional[str] = None,
        artifacts: Optional[BlogArtifacts] = None,
    ) -> Optional[dict[str, Any]]:
        """Patch job fields and refresh updated_at."""
        existing = await self.get_job(job_id)
        if not existing:
            logger.error("Update failed: job %s not found", job_id)
            return None

        fields: list[str] = ["updated_at = ?"]
        values: list[Any] = [_utc_now()]

        if status is not None:
            fields.append("status = ?")
            values.append(status.value)
        if error_message is not None:
            fields.append("error_message = ?")
            values.append(error_message)
        if video_title is not None:
            fields.append("video_title = ?")
            values.append(video_title)
        if artifacts is not None:
            fields.append("artifacts_json = ?")
            values.append(artifacts.model_dump_json())

        values.append(job_id)
        sql = f"UPDATE jobs SET {', '.join(fields)} WHERE id = ?"

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(sql, values)
            await db.commit()

        logger.info("Updated job %s status=%s", job_id, status or existing["status"])
        return await self.get_job(job_id)

    def _row_to_dict(self, row: aiosqlite.Row) -> dict[str, Any]:
        """Convert DB row to API-friendly dict."""
        data = dict(row)
        if data.get("artifacts_json"):
            data["artifacts"] = json.loads(data["artifacts_json"])
        else:
            data["artifacts"] = None
        return data
