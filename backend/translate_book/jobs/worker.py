from __future__ import annotations

import asyncio
import os
import shutil
import socket
import traceback
import urllib.error
import urllib.request

from translate_book.database.db import Database
from translate_book.epub.archive import EpubError
from translate_book.jobs.eta import estimate_remaining
from translate_book.jobs.models import JobStatus
from translate_book.jobs.processor import process_epub_job
from translate_book.jobs.repository import JobsRepository


POLL_INTERVAL_SECONDS = float(os.getenv("JOB_POLL_INTERVAL_SECONDS", "2"))
RETENTION_DAYS = max(1, int(os.getenv("JOB_RETENTION_DAYS", "30")))
CLEANUP_INTERVAL_SECONDS = 24 * 60 * 60


async def run_worker() -> None:
    database = Database()
    repository = JobsRepository(database)
    await repository.initialize()
    await database.ensure_translation_table()

    worker_lock = None
    while worker_lock is None:
        worker_lock = await repository.acquire_worker_lock()
        if worker_lock is None:
            print("Другой worker уже обрабатывает очередь; ожидаю освобождения блокировки.")
            await asyncio.sleep(POLL_INTERVAL_SECONDS)

    worker_id = f"{socket.gethostname()}:{os.getpid()}"
    try:
        await repository.requeue_interrupted_jobs()
        next_cleanup = 0.0
        while True:
            loop = asyncio.get_running_loop()
            if loop.time() >= next_cleanup:
                for workspace in await repository.expired_job_workspaces(RETENTION_DAYS):
                    await asyncio.to_thread(shutil.rmtree, workspace, True)
                next_cleanup = loop.time() + CLEANUP_INTERVAL_SECONDS
            if not await asyncio.to_thread(_model_ready):
                await asyncio.sleep(POLL_INTERVAL_SECONDS)
                continue
            job = await repository.claim_next_job(worker_id)
            if job is None:
                await asyncio.sleep(POLL_INTERVAL_SECONDS)
                continue

            print(f"Начинаю задачу {job.job_id}: {job.original_filename}")
            historical_duration, historical_samples = await repository.get_mode_calibration(job.validate)
            recent_durations = list(job.recent_chunk_seconds)

            async def on_progress(progress: dict) -> None:
                chunk_seconds = progress.get("chunk_seconds")
                if chunk_seconds is not None:
                    recent_durations.append(float(chunk_seconds))
                    del recent_durations[:-20]
                remaining = max(0, progress["total_chunks"] - progress["completed_chunks"])
                eta = estimate_remaining(
                    job.validate,
                    remaining,
                    recent_durations,
                    historical_duration,
                    historical_samples,
                )
                await repository.update_progress(
                    job.job_id,
                    phase=progress["phase"],
                    current_file=progress.get("current_file"),
                    total_chunks=progress["total_chunks"],
                    completed_chunks=progress["completed_chunks"],
                    eta_seconds=eta.seconds,
                    eta_confidence=eta.confidence,
                    chunk_seconds=chunk_seconds,
                )

            async def on_file_complete(checkpoint: dict) -> None:
                await repository.checkpoint_file(
                    job.job_id,
                    checkpoint["relative_path"],
                    completed_chunks=checkpoint["completed_chunks"],
                )

            try:
                await process_epub_job(job, on_progress, on_file_complete)
                await repository.finish_job(
                    job.job_id,
                    status=JobStatus.COMPLETED,
                    phase="completed",
                )
                print(f"Задача {job.job_id} завершена.")
            except Exception as exc:
                traceback.print_exc()
                safe_message = (
                    str(exc)
                    if isinstance(exc, EpubError)
                    else "Обработка не завершилась. Проверьте подключение модели и попробуйте снова."
                )
                await repository.finish_job(
                    job.job_id,
                    status=JobStatus.FAILED,
                    phase="failed",
                    error_message=safe_message,
                )
                print(f"Задача {job.job_id} завершилась ошибкой.")
    finally:
        await repository.release_worker_lock(worker_lock)
        await database.close()


def _model_ready() -> bool:
    base_url = os.getenv("LLM_BASE_URL", "http://localhost:8082/v1").rstrip("/")
    request = urllib.request.Request(
        f"{base_url}/models",
        headers={"Authorization": "Bearer Gemma-4"},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, TimeoutError):
        return False


if __name__ == "__main__":
    asyncio.run(run_worker())
