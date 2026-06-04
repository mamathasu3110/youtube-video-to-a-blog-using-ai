"""Pydantic schemas for API requests and responses."""
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    """Pipeline lifecycle states for a conversion job."""

    PENDING = "pending"
    FETCHING = "fetching"
    TRANSCRIBING = "transcribing"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class CreateJobRequest(BaseModel):
    """Request body to start a YouTube-to-blog job."""

    youtube_url: str = Field(..., min_length=10, description="Full YouTube watch URL")


class BlogArtifacts(BaseModel):
    """Generated blog components from the pipeline."""

    title: str = ""
    meta_description: str = ""
    transcript: str = ""
    description: str = ""
    content: str = ""
    conclusion: str = ""
    markdown: str = ""


class JobResponse(BaseModel):
    """Public job view returned by the API."""

    id: str
    youtube_url: str
    video_id: str
    status: JobStatus
    error_message: Optional[str] = None
    video_title: Optional[str] = None
    artifacts: Optional[BlogArtifacts] = None
    created_at: datetime
    updated_at: datetime


class JobListResponse(BaseModel):
    """Paginated list of jobs."""

    jobs: list[JobResponse]
    total: int
