from __future__ import annotations

import inspect
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from translate_book.epub.archive import (
    build_epub,
    create_working_copy,
    extract_epub,
    inspect_epub,
    restore_incomplete_files,
)
from translate_book.jobs.models import JobRecord
from translate_book.pipeline.validation_blocks import ValidationBlocks


Callback = Callable[[dict[str, Any]], Any]


@dataclass(frozen=True)
class JobResult:
    output_path: Path
    total_files: int
    total_chunks: int
    completed_chunks: int


async def process_epub_job(
    job: JobRecord,
    progress_callback: Callback,
    checkpoint_callback: Callback,
) -> JobResult:
    metadata = inspect_epub(job.upload_path)
    if not job.original_dir.exists():
        metadata = extract_epub(job.upload_path, job.original_dir)
    if not job.working_dir.exists():
        create_working_copy(job.original_dir, job.working_dir)

    completed_files = set(job.completed_file_paths)
    restore_incomplete_files(job.original_dir, job.working_dir, metadata, completed_files)
    source_files = [
        job.original_dir.joinpath(*Path(path).parts)
        for path in metadata.spine_paths
    ]
    total_chunks = sum(ValidationBlocks.count_chunks(path) for path in source_files)
    pending_files = [
        job.working_dir.joinpath(*Path(path).parts)
        for path in metadata.spine_paths
        if path not in completed_files
    ]

    async def on_file_progress(progress: dict[str, Any]) -> None:
        result = progress_callback(progress)
        if inspect.isawaitable(result):
            await result

    async def on_file_checkpoint(checkpoint: dict[str, Any]) -> None:
        result = checkpoint_callback(checkpoint)
        if inspect.isawaitable(result):
            await result

    pipeline = ValidationBlocks(job_id=job.job_id)
    await pipeline.iter_step_from_book(
        job.working_dir,
        validate=job.validate,
        files=pending_files,
        translate_then_validate=job.validate,
        progress_callback=on_file_progress,
        file_complete_callback=on_file_checkpoint,
        total_chunks=total_chunks,
        completed_chunks=job.completed_chunks,
        total_files=len(metadata.spine_paths),
        completed_files=job.completed_file_count,
    )

    packaging_progress = progress_callback(
        {
            "phase": "packaging",
            "current_file": None,
            "completed_chunks": total_chunks,
            "total_chunks": total_chunks,
            "completed_files": len(metadata.spine_paths),
            "total_files": len(metadata.spine_paths),
            "chunk_seconds": None,
        }
    )
    if inspect.isawaitable(packaging_progress):
        await packaging_progress
    build_epub(job.working_dir, job.output_path)
    completed_progress = progress_callback(
        {
            "phase": "completed",
            "current_file": None,
            "completed_chunks": total_chunks,
            "total_chunks": total_chunks,
            "completed_files": len(metadata.spine_paths),
            "total_files": len(metadata.spine_paths),
            "chunk_seconds": None,
        }
    )
    if inspect.isawaitable(completed_progress):
        await completed_progress
    return JobResult(job.output_path, len(metadata.spine_paths), total_chunks, total_chunks)
