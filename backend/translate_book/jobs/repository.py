from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import UUID

from translate_book.database.db import Database
from translate_book.jobs.models import JobRecord, JobStatus

WORKER_ADVISORY_LOCK_KEY = 73310411


class JobsRepository:
    """PostgreSQL persistence for translation jobs and ETA calibration."""

    def __init__(self, database: Database | None = None) -> None:
        self.database = database or Database()

    async def initialize(self) -> None:
        await self.database.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                job_id UUID PRIMARY KEY,
                original_filename TEXT NOT NULL,
                validate BOOLEAN NOT NULL DEFAULT FALSE,
                status TEXT NOT NULL DEFAULT 'queued'
                    CHECK (status IN ('queued', 'running', 'completed', 'failed')),
                phase TEXT NOT NULL DEFAULT 'queued',
                upload_path TEXT NOT NULL,
                original_dir TEXT NOT NULL,
                working_dir TEXT NOT NULL,
                output_path TEXT NOT NULL,
                total_files INTEGER NOT NULL DEFAULT 0,
                completed_file_paths TEXT[] NOT NULL DEFAULT '{}',
                completed_file_count INTEGER NOT NULL DEFAULT 0,
                total_chunks INTEGER NOT NULL DEFAULT 0,
                completed_chunks INTEGER NOT NULL DEFAULT 0,
                checkpoint_completed_chunks INTEGER NOT NULL DEFAULT 0,
                current_file TEXT,
                eta_seconds INTEGER,
                eta_confidence TEXT NOT NULL DEFAULT 'low',
                average_chunk_seconds DOUBLE PRECISION,
                chunk_sample_count INTEGER NOT NULL DEFAULT 0,
                recent_chunk_seconds DOUBLE PRECISION[] NOT NULL DEFAULT '{}',
                checkpoint_average_chunk_seconds DOUBLE PRECISION,
                checkpoint_chunk_sample_count INTEGER NOT NULL DEFAULT 0,
                checkpoint_recent_chunk_seconds DOUBLE PRECISION[] NOT NULL DEFAULT '{}',
                error_message TEXT,
                worker_id TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                started_at TIMESTAMPTZ,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                completed_at TIMESTAMPTZ
            )
            """
        )
        await self.database.execute(
            "CREATE INDEX IF NOT EXISTS jobs_queue_created_idx ON jobs (created_at) WHERE status = 'queued'"
        )
        await self.database.execute(
            "CREATE INDEX IF NOT EXISTS jobs_mode_completed_idx ON jobs (validate, completed_at) WHERE status = 'completed'"
        )
        await self.database.execute(
            "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS checkpoint_completed_chunks INTEGER NOT NULL DEFAULT 0"
        )
        await self.database.execute(
            "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS checkpoint_average_chunk_seconds DOUBLE PRECISION"
        )
        await self.database.execute(
            "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS checkpoint_chunk_sample_count INTEGER NOT NULL DEFAULT 0"
        )
        await self.database.execute(
            "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS checkpoint_recent_chunk_seconds DOUBLE PRECISION[] NOT NULL DEFAULT '{}'"
        )

    async def create_job(
        self,
        *,
        job_id: UUID,
        original_filename: str,
        validate: bool,
        upload_path: Path,
        original_dir: Path,
        working_dir: Path,
        output_path: Path,
        total_files: int,
        total_chunks: int,
        eta_seconds: int | None,
        eta_confidence: str,
    ) -> JobRecord:
        row = await self.database.fetch_all(
            """
            INSERT INTO jobs (
                job_id, original_filename, validate, upload_path, original_dir,
                working_dir, output_path, total_files, total_chunks,
                eta_seconds, eta_confidence
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            RETURNING *
            """,
            (
                job_id,
                original_filename,
                validate,
                str(upload_path),
                str(original_dir),
                str(working_dir),
                str(output_path),
                total_files,
                total_chunks,
                eta_seconds,
                eta_confidence,
            ),
        )
        return self._to_job(row[0])

    async def get_job(self, job_id: UUID) -> JobRecord | None:
        rows = await self.database.fetch_all("SELECT * FROM jobs WHERE job_id = $1", (job_id,))
        return self._to_job(rows[0]) if rows else None

    async def claim_next_job(self, worker_id: str) -> JobRecord | None:
        row = await self.database.fetch_one(
            """
            WITH candidate AS (
                SELECT job_id FROM jobs
                WHERE status = 'queued'
                  AND NOT EXISTS (SELECT 1 FROM jobs WHERE status = 'running')
                ORDER BY created_at
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE jobs AS job
            SET status = 'running',
                phase = 'preparing',
                worker_id = $1,
                started_at = COALESCE(started_at, NOW()),
                updated_at = NOW(),
                error_message = NULL
            FROM candidate
            WHERE job.job_id = candidate.job_id
            RETURNING job.*
            """,
            (worker_id,),
        )
        return self._to_job(row) if row else None

    async def acquire_worker_lock(self) -> Any | None:
        pool = await self.database._get_pool()
        connection = await pool.acquire()
        acquired = await connection.fetchval(
            "SELECT pg_try_advisory_lock($1)", WORKER_ADVISORY_LOCK_KEY
        )
        if not acquired:
            await pool.release(connection)
            return None
        return connection

    async def release_worker_lock(self, connection: Any) -> None:
        pool = await self.database._get_pool()
        try:
            await connection.execute("SELECT pg_advisory_unlock($1)", WORKER_ADVISORY_LOCK_KEY)
        finally:
            await pool.release(connection)

    async def requeue_interrupted_jobs(self) -> int:
        result = await self.database.execute(
            """
            UPDATE jobs
            SET status = 'queued', phase = 'recovering', worker_id = NULL,
                completed_chunks = checkpoint_completed_chunks,
                average_chunk_seconds = checkpoint_average_chunk_seconds,
                chunk_sample_count = checkpoint_chunk_sample_count,
                recent_chunk_seconds = checkpoint_recent_chunk_seconds,
                current_file = NULL,
                updated_at = NOW(), error_message = NULL
            WHERE status = 'running'
            """
        )
        return int(result.rsplit(" ", 1)[-1])

    async def update_progress(
        self,
        job_id: UUID,
        *,
        phase: str,
        current_file: str | None,
        total_chunks: int,
        completed_chunks: int,
        eta_seconds: int | None,
        eta_confidence: str,
        chunk_seconds: float | None = None,
    ) -> None:
        await self.database.execute(
            """
            UPDATE jobs SET
                phase = $2,
                current_file = $3,
                total_chunks = GREATEST(total_chunks, $4),
                completed_chunks = GREATEST(completed_chunks, $5),
                eta_seconds = $6,
                eta_confidence = $7,
                average_chunk_seconds = CASE
                    WHEN $8::DOUBLE PRECISION IS NULL THEN average_chunk_seconds
                    WHEN average_chunk_seconds IS NULL THEN $8
                    ELSE ((average_chunk_seconds * chunk_sample_count) + $8)
                         / (chunk_sample_count + 1)
                END,
                chunk_sample_count = chunk_sample_count + CASE WHEN $8::DOUBLE PRECISION IS NULL THEN 0 ELSE 1 END,
                recent_chunk_seconds = CASE
                    WHEN $8::DOUBLE PRECISION IS NULL THEN recent_chunk_seconds
                    WHEN cardinality(recent_chunk_seconds) >= 20
                        THEN recent_chunk_seconds[2:20] || ARRAY[$8]::DOUBLE PRECISION[]
                    ELSE recent_chunk_seconds || ARRAY[$8]::DOUBLE PRECISION[]
                END,
                updated_at = NOW()
            WHERE job_id = $1 AND status = 'running'
            """,
            job_id,
            phase,
            current_file,
            total_chunks,
            completed_chunks,
            eta_seconds,
            eta_confidence,
            chunk_seconds,
        )

    async def checkpoint_file(
        self,
        job_id: UUID,
        relative_path: str,
        *,
        completed_chunks: int,
    ) -> None:
        await self.database.execute(
            """
            UPDATE jobs SET
                completed_file_paths = CASE
                    WHEN $2 = ANY(completed_file_paths) THEN completed_file_paths
                    ELSE array_append(completed_file_paths, $2)
                END,
                completed_file_count = cardinality(CASE
                    WHEN $2 = ANY(completed_file_paths) THEN completed_file_paths
                    ELSE array_append(completed_file_paths, $2)
                END),
                completed_chunks = GREATEST(completed_chunks, $3),
                checkpoint_completed_chunks = GREATEST(checkpoint_completed_chunks, $3),
                checkpoint_average_chunk_seconds = average_chunk_seconds,
                checkpoint_chunk_sample_count = chunk_sample_count,
                checkpoint_recent_chunk_seconds = recent_chunk_seconds,
                current_file = NULL,
                phase = 'processing',
                updated_at = NOW()
            WHERE job_id = $1 AND status = 'running'
            """,
            job_id,
            relative_path,
            completed_chunks,
        )

    async def finish_job(
        self,
        job_id: UUID,
        *,
        status: JobStatus,
        phase: str,
        error_message: str | None = None,
    ) -> None:
        if status not in (JobStatus.COMPLETED, JobStatus.FAILED):
            raise ValueError("finish_job accepts only completed or failed status")
        await self.database.execute(
            """
            UPDATE jobs SET status = $2, phase = $3, error_message = $4,
                eta_seconds = CASE WHEN $2 = 'completed' THEN 0 ELSE eta_seconds END,
                eta_confidence = CASE WHEN $2 = 'completed' THEN 'high' ELSE eta_confidence END,
                completed_at = NOW(), updated_at = NOW(), worker_id = NULL
            WHERE job_id = $1
            """,
            job_id,
            status.value,
            phase,
            error_message,
        )

    async def get_mode_calibration(self, validate: bool) -> tuple[float | None, int]:
        row = await self.database.fetch_one(
            """
            SELECT CASE WHEN SUM(chunk_sample_count) > 0
                        THEN SUM(average_chunk_seconds * chunk_sample_count) / SUM(chunk_sample_count)
                        ELSE NULL END AS average_seconds,
                   COALESCE(SUM(chunk_sample_count), 0)::INTEGER AS samples
            FROM jobs
            WHERE validate = $1 AND status = 'completed'
            """,
            (validate,),
        )
        return row["average_seconds"], row["samples"]

    async def expired_job_workspaces(self, retention_days: int) -> list[Path]:
        """Return file roots for terminal jobs past the configured retention period."""
        rows = await self.database.fetch_all(
            """
            SELECT DISTINCT regexp_replace(output_path, '/[^/]+$', '') AS workspace
            FROM jobs
            WHERE status IN ('completed', 'failed')
              AND completed_at < NOW() - ($1 * INTERVAL '1 day')
            """,
            (retention_days,),
        )
        return [Path(row["workspace"]) for row in rows]

    @staticmethod
    def _to_job(row: dict[str, Any]) -> JobRecord:
        return JobRecord(
            job_id=row["job_id"],
            original_filename=row["original_filename"],
            validate=row["validate"],
            status=JobStatus(row["status"]),
            phase=row["phase"],
            upload_path=Path(row["upload_path"]),
            original_dir=Path(row["original_dir"]),
            working_dir=Path(row["working_dir"]),
            output_path=Path(row["output_path"]),
            total_files=row["total_files"],
            completed_file_paths=tuple(row["completed_file_paths"] or ()),
            completed_file_count=row["completed_file_count"],
            total_chunks=row["total_chunks"],
            completed_chunks=row["completed_chunks"],
            current_file=row["current_file"],
            eta_seconds=row["eta_seconds"],
            eta_confidence=row["eta_confidence"],
            average_chunk_seconds=row["average_chunk_seconds"],
            chunk_sample_count=row["chunk_sample_count"],
            recent_chunk_seconds=tuple(row["recent_chunk_seconds"] or ()),
            error_message=row["error_message"],
            created_at=row["created_at"],
            started_at=row["started_at"],
            updated_at=row["updated_at"],
            completed_at=row["completed_at"],
            worker_id=row["worker_id"],
        )
