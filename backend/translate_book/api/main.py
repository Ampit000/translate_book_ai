from __future__ import annotations

import os
import shutil
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from translate_book.database.db import Database
from translate_book.epub.archive import EpubError, EpubMetadata, extract_epub, create_working_copy
from translate_book.jobs.eta import estimate_remaining
from translate_book.jobs.models import JobRecord
from translate_book.jobs.repository import JobsRepository
from translate_book.jobs.workspace import workspace_for_job
from translate_book.soup.create import CreateSoup
from translate_book.api.schemas import JobAccepted, JobStatusResponse, HealthResponse


load_dotenv()

MAX_UPLOAD_BYTES = int(os.getenv("MAX_EPUB_UPLOAD_BYTES", str(500 * 1024 * 1024)))
STORAGE_ROOT = Path(os.getenv("JOB_STORAGE_ROOT", "/tmp/translate-book-jobs"))
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
DB = Database()
JOBS = JobsRepository(DB)
SOUP = CreateSoup()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await JOBS.initialize()
    await DB.ensure_translation_table()
    yield
    await DB.close()


app = FastAPI(title="EPUB Translation API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    try:
        if not await DB.check_connection():
            raise HTTPException(status_code=503, detail="PostgreSQL недоступен.")
        return HealthResponse(status="ok")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Сервис временно недоступен.") from exc


@app.post("/api/jobs", response_model=JobAccepted, status_code=202)
async def create_job(
    file: UploadFile = File(...),
    validate: bool = Form(False),
) -> JobAccepted:
    filename = Path((file.filename or "book.epub").replace("\\", "/")).name
    if not filename.lower().endswith(".epub"):
        raise HTTPException(status_code=400, detail="Загрузите файл с расширением .epub.")

    job_id = uuid4()
    workspace = workspace_for_job(STORAGE_ROOT, job_id)
    workspace.root.mkdir(parents=True, exist_ok=False)
    size = 0
    try:
        with workspace.upload_path.open("wb") as target:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Размер EPUB превышает лимит {MAX_UPLOAD_BYTES // (1024 * 1024)} МБ.",
                    )
                target.write(chunk)

        metadata = await run_in_threadpool(extract_epub, workspace.upload_path, workspace.original_dir)
        await run_in_threadpool(create_working_copy, workspace.original_dir, workspace.working_dir)
        total_chunks = await run_in_threadpool(_count_chunks, workspace.original_dir, metadata)
        historical_duration, historical_samples = await JOBS.get_mode_calibration(validate)
        eta = estimate_remaining(
            validate,
            total_chunks,
            (),
            historical_duration,
            historical_samples,
        )
        job = await JOBS.create_job(
            job_id=job_id,
            original_filename=filename,
            validate=validate,
            upload_path=workspace.upload_path,
            original_dir=workspace.original_dir,
            working_dir=workspace.working_dir,
            output_path=workspace.output_path,
            total_files=len(metadata.spine_paths),
            total_chunks=total_chunks,
            eta_seconds=eta.seconds,
            eta_confidence=eta.confidence,
        )
        return JobAccepted(
            job_id=job.job_id,
            status=job.status.value,
            total_files=job.total_files,
            total_chunks=job.total_chunks,
            eta_seconds=job.eta_seconds,
            eta_confidence=job.eta_confidence,
        )
    except EpubError as exc:
        shutil.rmtree(workspace.root, ignore_errors=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except HTTPException:
        shutil.rmtree(workspace.root, ignore_errors=True)
        raise
    except Exception as exc:
        shutil.rmtree(workspace.root, ignore_errors=True)
        raise HTTPException(status_code=503, detail="Не удалось принять EPUB. Проверьте соединение и повторите попытку.") from exc
    finally:
        await file.close()


@app.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job(job_id: UUID) -> JobStatusResponse:
    job = await JOBS.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    now = datetime.now(timezone.utc)
    elapsed_from = job.started_at or job.created_at
    elapsed_seconds = max(0, int((now - elapsed_from).total_seconds()))
    return JobStatusResponse(
        job_id=job.job_id,
        original_filename=job.original_filename,
        status=job.status.value,
        phase=job.phase,
        validate=job.validate,
        completed_files=job.completed_file_count,
        total_files=job.total_files,
        completed_chunks=job.completed_chunks,
        total_chunks=job.total_chunks,
        elapsed_seconds=elapsed_seconds,
        eta_seconds=job.eta_seconds,
        eta_confidence=job.eta_confidence,
        current_file=job.current_file,
        error=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        download_url=f"/api/jobs/{job.job_id}/download" if job.status.value == "completed" else None,
    )


@app.get("/api/jobs/{job_id}/download")
async def download_job(job_id: UUID) -> FileResponse:
    job = await JOBS.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    if job.status.value != "completed" or not job.output_path.is_file():
        raise HTTPException(status_code=409, detail="EPUB ещё не готов к скачиванию.")
    safe_stem = Path(job.original_filename).stem or "book"
    return FileResponse(
        job.output_path,
        media_type="application/epub+zip",
        filename=f"{safe_stem}-translated.epub",
    )


def _count_chunks(original_dir: Path, metadata: EpubMetadata) -> int:
    total = 0
    for relative_path in metadata.spine_paths:
        html = original_dir.joinpath(*Path(relative_path).parts).read_text(encoding="utf-8")
        soup = SOUP.create_soup_lxml_html(html)
        blocks = SOUP.create_soup_block(soup)
        current_length = 0
        current_count = 0
        for block in blocks:
            block_length = len(str(block))
            if current_length + block_length > 1000 and current_count:
                total += 1
                current_length = block_length
                current_count = 1
            else:
                current_length += block_length
                current_count += 1
        if current_count:
            total += 1
    return total
