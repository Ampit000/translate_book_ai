from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from uuid import UUID


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True)
class JobRecord:
    job_id: UUID
    original_filename: str
    validate: bool
    status: JobStatus
    phase: str
    upload_path: Path
    original_dir: Path
    working_dir: Path
    output_path: Path
    total_files: int
    completed_file_paths: tuple[str, ...]
    completed_file_count: int
    total_chunks: int
    completed_chunks: int
    current_file: str | None
    eta_seconds: int | None
    eta_confidence: str
    average_chunk_seconds: float | None
    chunk_sample_count: int
    recent_chunk_seconds: tuple[float, ...]
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    updated_at: datetime
    completed_at: datetime | None
    worker_id: str | None
