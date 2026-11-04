from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class JobAccepted(BaseModel):
    job_id: UUID
    status: str
    total_files: int
    total_chunks: int
    eta_seconds: int | None
    eta_confidence: str


class JobStatusResponse(BaseModel):
    job_id: UUID
    original_filename: str
    status: str
    phase: str
    validate: bool
    completed_files: int
    total_files: int
    completed_chunks: int
    total_chunks: int
    elapsed_seconds: int
    eta_seconds: int | None
    eta_confidence: str
    current_file: str | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    download_url: str | None


class HealthResponse(BaseModel):
    status: str
