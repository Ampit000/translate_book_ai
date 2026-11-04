# EPUB Translation UI Design

## Intent

Add a Russian-language Vue interface for uploading an EPUB, choosing translation with or without validation, watching progress and a remaining-time estimate, and downloading the translated EPUB. Keep all Python backend code and its Python project metadata under a root-level `backend/` directory, the Vue app under a root-level `frontend/` directory, and the Compose configuration at the repository root. The API and worker must run as Docker services and reuse the current translation pipeline.

## Goals

- Accept EPUB uploads and reject unsupported or malformed files with a useful error.
- Extract the EPUB into an isolated per-job temporary workspace, process HTML/XHTML through the existing pipeline, then rebuild a downloadable EPUB while preserving the package files and assets.
- Let the user choose whether the translation run includes validation.
- Expose job state, completed/total chunks, current phase, ETA, and errors to the Vue UI.
- Persist job state and progress in a PostgreSQL `jobs` table so API restarts do not erase job context.
- Let the browser restore the active job after closing and reopening through `localStorage`.
- Estimate remaining time from the number of chunks still to process and measured processing time, with separate history for validated and unvalidated runs. Show a lower-confidence preliminary estimate before live measurements are available.
- Run the API backend in Docker Compose and keep uploaded files and generated outputs out of the source tree.

## Non-goals

- Replacing the current translation model, prompt set, database, or translation workflow.
- Reworking Kafka as the job queue for the first version.
- Supporting EPUB editing beyond translating the existing HTML/XHTML content.
- Making the API or worker horizontally scalable.

## Existing constraints

- The current entry point is a CLI; there is no HTTP API, Vue app, or EPUB parser.
- `ValidationBlocks.iter_step_from_book()` accepts a directory, chunks HTML elements, and writes placeholders before later database output replaces them.
- `docker-compose.yaml` already defines PostgreSQL, Kafka, and llama.cpp services.
- The current pipeline does not report per-chunk progress. It must gain a progress reporting seam for status and ETA without changing its translation behavior.
- Current timing estimates are fixed character-rate calculations. They are not suitable as the live ETA source.

## Approaches considered

1. **FastAPI API plus a PostgreSQL-backed worker service (selected).** The API stores upload/job metadata in PostgreSQL, while a separate Compose worker claims jobs and runs the existing pipeline. This keeps translation alive across API container restarts and lets the browser reconnect to durable status. It adds a worker service and explicit checkpoint/recovery handling.
2. **FastAPI API with in-process background jobs.** This is smaller and could reuse the pipeline directly, but an API restart would terminate an active translation even if its status were saved in PostgreSQL. It does not meet the restart requirement.

## Design

### Backend and job lifecycle

- Add a FastAPI application with endpoints to upload an EPUB and select the validation mode, poll a job, and download its completed output.
- Give each upload a generated job ID and isolated working directory outside the repository. Validate the extension, ZIP container, and EPUB package metadata before starting work.
- Extract the archive, locate its OPF manifest/spine, and process the book's HTML/XHTML content using the existing pipeline. Preserve unrelated assets and EPUB package structure when rebuilding the output. When creating the output ZIP, write `mimetype` first and use the ZIP `STORED` method for that entry; compress the remaining entries normally.
- Create a PostgreSQL `jobs` table containing job ID, status, validation mode, upload/work/output paths, current phase, total/completed chunks, ETA fields, timestamps, and actionable error details.
- Run translation in a separate worker service in Docker Compose. The worker claims queued jobs from PostgreSQL, serializes model work for the single local model server, and updates the job row after each chunk and phase transition.
- Add optional progress reporting to the pipeline at chunk boundaries, but commit durable recovery checkpoints only after an entire HTML/XHTML file has been translated and written successfully. Persist completed file identifiers in the job row.
- Keep the original extracted EPUB immutable and process a separate working copy. On recovery, restore any incomplete file from the original extraction and resume at the next file after the last completed-file checkpoint; this prevents partially translated markup from becoming a recovery input.
- Keep the API stateless with respect to job progress: it reads the PostgreSQL row to serve status and download requests. Generated EPUBs and workspaces live in a configurable Docker volume shared by the API and worker.
- On worker startup, recover jobs left in `running` from the latest completed-file checkpoint. If a job cannot be resumed safely, mark it failed with an actionable error rather than silently losing its state.
- Clean up abandoned upload and extraction directories after a configurable retention period; retain completed downloads long enough for the user to retrieve them.

### ETA

- Before processing begins, estimate chunk count from the parsed HTML and the pipeline's chunking rules.
- Predict an initial duration using a rolling average of completed chunk durations for the selected mode, seeded from saved per-mode calibration when available. If there is no calibration, use the first completed chunks to refine the estimate and label the initial value approximate.
- During processing, calculate remaining time from chunks left and a smoothed average of recent chunk durations; update after each chunk. Include current validation/retry overhead in observed durations.
- Do not use character count alone as the live estimator. Character count is only used to estimate chunk count before the first run.
- Persist aggregate calibration by mode in PostgreSQL so future jobs can use prior completed processing measurements.
- Store each completed job's per-mode average chunk duration and sample count in `jobs` so calibration can be derived from prior completed jobs.

### Frontend

- Add a Vue/Vite single-page interface in a new frontend directory.
- The upload view shows the selected EPUB, validation toggle, and start action.
- The active-job view shows phase, progress bar, completed/total chunks, elapsed time, and ETA; the ETA is clearly marked approximate until enough chunks have completed.
- The completed state offers a translated EPUB download; failures show the backend's actionable error message and allow a new upload.
- Save the current `active_job_id` in `localStorage`; on page load, restore that job and resume polling until it completes or fails. Clear it after completion, failure, or an explicit new-job action.
- Poll the status endpoint at a modest interval while a job is active. Configure the backend base URL for local Vite development and Compose deployment.
- Serve the Vue app from the Vite development server during development. Production static hosting can be added separately if needed; the required backend runs in Docker Compose.

### Docker and configuration

- Add API and worker Docker services to the existing Compose file. Reuse the same application image with separate commands where practical.
- Configure the API container to connect to Compose service names for PostgreSQL and llama.cpp, and expose its HTTP port to the host.
- Mount a named volume for job workspaces and downloadable results in both API and worker. Keep model credentials and service configuration in environment variables.
- Add only the Python API and EPUB parsing dependencies needed for the service.

## Acceptance criteria

- A user can upload a valid EPUB, select validation on or off, and start processing from the Vue page.
- The backend runs in Docker Compose and processes the book through the existing pipeline.
- The UI receives live job status and per-chunk progress, displays a changing ETA, and allows downloading the resulting EPUB.
- Invalid EPUBs and pipeline failures produce visible errors without leaving partial output presented as a successful book.
- ETA uses measured chunk durations and mode-specific calibration, and improves as the job progresses.
- Restarting the API container does not stop the separate worker or erase job status; after closing and reopening the browser, the UI restores the job from `localStorage`.
- Recovery resumes from the last fully completed HTML/XHTML file; an incomplete file is restored from the immutable extraction before it is processed again.
- The rebuilt EPUB ZIP contains `mimetype` as its first entry, stored without compression.
- Existing CLI actions continue to work.

## Open implementation choices

- The current pipeline writes intermediate placeholders and database records. The implementation should ensure that a job's rows and placeholders are isolated so concurrent or stale database rows cannot be applied to the wrong EPUB; the first version serializes jobs and should scope records by job ID.
- Interpret “with validation” as translating the uploaded EPUB and then validating the generated translation within the same job. The current CLI's validation mode processes existing database translations separately, so implementation must explicitly sequence these phases and report them separately in progress and ETA.
- The deployment is a single local Compose stack. Authentication, remote multi-user access, and production hosting are outside this design.
- Move the existing Python package, CLI entry point, and Python project metadata into `backend/`; preserve existing book data during the move unless the implementation proves it is unused and removal is necessary.
