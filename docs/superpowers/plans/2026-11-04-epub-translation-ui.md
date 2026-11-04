# EPUB Translation UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Vue upload UI and Dockerized FastAPI/worker flow for translating EPUB files with optional validation, durable job recovery, progress/ETA, and EPUB download.

**Architecture:** Keep all Python code and Python project metadata in `backend/`, the Vue app in `frontend/`, and Compose at the repository root. The Vue client uploads to a stateless FastAPI service. FastAPI stores job metadata in PostgreSQL and files on a shared volume; a separate serialized worker processes one job at a time, reporting live chunk progress and checkpointing only after complete HTML/XHTML files. On recovery, it restores an incomplete file from immutable extracted input and resumes after the last completed-file checkpoint.

**Tech Stack:** Python 3.12, FastAPI, asyncpg/PostgreSQL, existing BeautifulSoup/LLM pipeline, Python `zipfile`, Vue 3, Vite, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-11-04-epub-translation-ui-design.md`

## Global Constraints

- The backend runs as Docker Compose services and uses Compose service names for PostgreSQL and llama.cpp.
- The frontend stores the active job ID as `active_job_id` in `localStorage` and restores status polling after reload.
- Durable recovery checkpoints are written only after a complete HTML/XHTML file has been translated and saved.
- Keep the original extracted EPUB immutable; restore any incomplete file from it before resuming.
- Put `mimetype` first in the output ZIP and store it with ZIP `STORED` (no compression).
- “With validation” means translate the uploaded EPUB, then validate the generated translation during the same job.
- Serialize jobs against the single local model server; preserve existing CLI actions.
- All backend Python code, CLI code, prompts, and Python dependency metadata live under `backend/`; frontend source lives under `frontend/`.
- Preserve existing book data and modified translated EPUB files during the backend package move.

## Review Focus

- EPUB with `mimetype` not originally first or compressed: output still has it first and uncompressed.
- Invalid ZIP, missing `mimetype`, malformed OPF, or missing spine resource: reject before worker execution with actionable error.
- Worker interruption during a file: restore that file from immutable extracted input and resume after the last fully completed file.
- API restart during processing: worker continues and status remains retrievable from PostgreSQL.
- Browser closed and reopened: `active_job_id` reconnects to the correct job; terminal jobs clear the stored ID.

---

### Task 0: Move existing Python application into backend/

**Files:**
- Move: `main.py` to `backend/main.py`
- Move: `translate_book/` to `backend/translate_book/`
- Move: `pyproject.toml` to `backend/pyproject.toml`
- Move: `uv.lock` to `backend/uv.lock`

- [x] Relocate the current CLI, package, prompt files, book data, and project metadata under `backend/` without altering existing translated HTML content.
- [x] Update relative resource paths and local CLI usage so commands work from the repository root and inside the backend container.
- [x] Preserve the root `docker-compose.yaml`, root `.env`, `book/` source files, and the local `llama.cpp/` checkout.

---

### Task 1: Durable job storage and shared job contracts

**Files:**
- Create: `backend/translate_book/jobs/models.py`
- Create: `backend/translate_book/jobs/repository.py`
- Create: `backend/translate_book/jobs/__init__.py`
- Modify: `backend/translate_book/database/db.py`

**Interfaces:**
- Produce `JobStatus`, `JobRecord`, and `JobProgress` types for queued/running/completed/failed jobs.
- Produce async repository operations `create_job(...)`, `get_job(job_id)`, `claim_next_job(worker_id)`, `update_progress(...)`, `checkpoint_file(...)`, and `finish_job(...)`.
- `checkpoint_file` records the completed relative HTML/XHTML path and the durable progress counters in one transaction.

- [x] Add schema initialization for `jobs` and per-mode completed-job timing aggregates using PostgreSQL `CREATE TABLE IF NOT EXISTS`.
- [x] Implement atomic queued-job claiming with a PostgreSQL row lock and `SKIP LOCKED`, while enforcing single-job model execution.
- [x] Implement job transitions and file-level checkpoints; persist a separate checkpoint for chunk/ETA counters so recovery drops progress from any partial file; prevent terminal jobs from being claimed again.

### Task 2: EPUB validation, extraction, recovery, and packaging

**Files:**
- Create: `backend/translate_book/epub/archive.py`
- Create: `backend/translate_book/epub/__init__.py`
- Create: `backend/translate_book/jobs/workspace.py`

**Interfaces:**
- `inspect_epub(path: Path) -> EpubMetadata` validates ZIP integrity, the uncompressed `mimetype` content, container.xml, OPF, manifest, and spine resources.
- `extract_epub(source: Path, original_dir: Path) -> EpubMetadata` safely extracts only archive members that remain under the workspace root.
- `create_working_copy(original_dir: Path, working_dir: Path) -> None` creates an independent processable tree.
- `restore_incomplete_files(original_dir: Path, working_dir: Path, completed_files: set[str]) -> None` restores each uncheckpointed HTML/XHTML resource from immutable extraction.
- `build_epub(working_dir: Path, output_path: Path) -> None` writes `mimetype` first with `ZIP_STORED`, then other members.

- [x] Implement container/OPF manifest and spine resolution while preserving archive-relative paths.
- [x] Reject invalid or unsafe archives before creating a queued job.
- [x] Implement immutable-input and working-copy directory layout per job.
- [x] Implement file-level recovery and EPUB packaging with the required `mimetype` ordering and compression method.

### Task 3: Per-file pipeline execution, validation mode, and progress

**Files:**
- Modify: `backend/translate_book/pipeline/validation_blocks.py`
- Modify: `backend/translate_book/llm/llm.py`
- Create: `backend/translate_book/jobs/processor.py`

**Interfaces:**
- `process_epub_job(job: JobRecord, progress_callback, checkpoint_callback) -> JobResult` processes spine HTML/XHTML in order.
- `ValidationBlocks.iter_step_from_book(...)` gains optional progress and file-complete callbacks without changing current CLI behavior when callbacks are omitted.
- Each file is processed end-to-end before the checkpoint callback is invoked.

- [x] Report chunk progress for the UI while keeping durable checkpoint calls at completed-file boundaries only.
- [x] For validation-enabled jobs, translate each file first and validate generated translations before committing that file's checkpoint.
- [x] Scope intermediate translation records and replacement keys to the job so stale rows cannot leak between jobs.
- [x] Ensure cancellation/failure leaves the original extraction intact and the current incomplete file recoverable.

### Task 4: Worker service, job state, and measured ETA

**Files:**
- Create: `backend/translate_book/jobs/worker.py`
- Create: `backend/translate_book/jobs/eta.py`
- Modify: `backend/translate_book/jobs/repository.py`

**Interfaces:**
- Worker repeatedly claims jobs, processes one at a time, and persists progress/checkpoints through the repository.
- `estimate_remaining(mode, chunks_remaining, recent_durations, historical_duration) -> EtaEstimate` returns seconds and confidence.
- Job rows retain completed-job per-mode average chunk duration and sample count for later calibration.

- [x] Implement startup recovery from the last complete-file checkpoint and restore uncheckpointed files before continuing.
- [x] Implement initial ETA from persisted per-mode history and update it from smoothed recent chunk durations and chunks remaining.
- [x] Include translation/validation phases, retries, and packaging in progress and timing; record terminal errors without exposing stack traces to the UI.

### Task 5: FastAPI upload, status, and download service

**Files:**
- Create: `backend/translate_book/api/main.py`
- Create: `backend/translate_book/api/schemas.py`
- Create: `backend/translate_book/api/__init__.py`
- Modify: `backend/pyproject.toml`
- Modify: `backend/uv.lock`

**Interfaces:**
- `POST /api/jobs` accepts multipart `file` plus `validate: bool`, validates and stores the upload, creates a queued job, and returns job ID and initial ETA.
- `GET /api/jobs/{job_id}` returns status, phase, completed/total counts, elapsed seconds, ETA seconds/confidence, and a safe error string.
- `GET /api/jobs/{job_id}/download` streams the completed EPUB only.
- `GET /api/health` returns service readiness.

- [x] Add FastAPI and ASGI server dependencies.
- [x] Keep `backend/pyproject.toml` and `backend/uv.lock` in sync for the new backend dependencies.
- [x] Implement the API endpoints backed by PostgreSQL job records and workspace storage.
- [x] Configure upload limits, CORS for Vite development, and safe download filenames.

### Task 6: Vue upload and reconnectable job UI

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/vite.config.js`
- Create: `frontend/index.html`
- Create: `frontend/src/main.js`
- Create: `frontend/src/App.vue`
- Create: `frontend/src/api.js`
- Create: `frontend/src/style.css`

**Interfaces:**
- Upload API call returns the job ID; the client stores it as `active_job_id`.
- Poll status while active and restore polling from `localStorage` on page load.
- Completed jobs expose a download link; failed jobs display the safe server error and a retry upload action.

- [x] Build the Russian-language EPUB upload form, validation toggle, progress/phase/ETA display, and terminal states.
- [x] Implement status polling, ETA/confidence formatting, localStorage restore/cleanup, and download handling.
- [x] Configure Vite API URL for local development against the Dockerized backend.

### Task 7: Docker Compose integration and operations

**Files:**
- Create: `backend/Dockerfile`
- Modify: `docker-compose.yaml`
- Modify: `.env.example` (create if absent)
- Create: `docs/epub-ui-operations.md`

**Interfaces:**
- Build the API/worker image from `backend/Dockerfile`; `api` and `worker` services use the same image and shared jobs volume. The worker connects to PostgreSQL and llama.cpp by Compose service names, and the API connects to PostgreSQL.
- API exposes its HTTP port; worker runs the worker command and restarts automatically.

- [x] Add backend container build, API and worker Compose services, environment configuration, health dependencies, and shared volume.
- [x] Keep runtime uploads/results outside the source tree and configure retention defaults.
- [x] Document Compose startup, local Vite development, upload limits, data-volume location, and restart/recovery behavior in `docs/epub-ui-operations.md`.
