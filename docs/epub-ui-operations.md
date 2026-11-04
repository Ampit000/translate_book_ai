# EPUB web app

## Start the backend

Copy `.env.example` to `.env` if the repository does not already have a configured `.env`, update the PostgreSQL credentials, then start the stack from the repository root:

```bash
docker compose up -d --build db llama-server api worker
```

The API is available at `http://localhost:8000`. Its health endpoint is `http://localhost:8000/api/health`. The API and worker run from the same image; PostgreSQL stores job state, and the `translation_jobs` Docker volume stores uploads, immutable EPUB extractions, working copies, and outputs.

The worker waits for the local model endpoint before taking jobs. It processes one job at a time. If the API container restarts, the worker continues and the browser can reconnect. If the worker itself restarts during a file, it restores that file from the immutable extraction and resumes after the last fully completed HTML/XHTML file.

## Start the Vue frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to `http://localhost:8000`. Set `VITE_API_PROXY_TARGET` if the API is exposed on another local address. For a directly hosted API, set `VITE_API_BASE_URL` to its base URL.

The page stores the active job ID in browser `localStorage`, so closing and reopening the page restores status polling. The translated EPUB is available from the completed job card.

## Limits and stored files

- The default upload limit is 500 MiB. Set `MAX_EPUB_UPLOAD_BYTES` in `.env` to change it.
- Job files are stored in the named Docker volume `translation_jobs`, mounted at `/data/jobs` in both backend services.
- The worker removes files for completed and failed jobs after 30 days by default. Set `JOB_RETENTION_DAYS` in `.env` to change this period; job status rows remain in PostgreSQL after their EPUB files are removed.
- EPUB `mimetype` is written first in the output archive using ZIP `STORED` (no compression).
- A fresh mode-specific ETA starts from historical per-chunk durations when available. A cold start uses the previous translation rates as a low-confidence per-chunk seed; the estimate then updates from measured chunks.
- Completed and failed jobs remain visible in PostgreSQL after file cleanup. Their EPUB downloads are available until the retention period expires; do not remove the volume while jobs or downloads need to be retained.
