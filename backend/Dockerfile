FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app/backend

COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY backend/ ./

ENV PATH="/app/backend/.venv/bin:${PATH}" \
    JOB_STORAGE_ROOT=/data/jobs

EXPOSE 8000

CMD ["uv", "run", "--project", "/app/backend", "--frozen", "--no-sync", "uvicorn", "translate_book.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
