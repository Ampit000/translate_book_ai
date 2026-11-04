from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID


@dataclass(frozen=True)
class JobWorkspace:
    root: Path
    upload_path: Path
    original_dir: Path
    working_dir: Path
    output_path: Path


def workspace_for_job(storage_root: Path, job_id: UUID) -> JobWorkspace:
    root = storage_root.resolve() / str(job_id)
    return JobWorkspace(
        root=root,
        upload_path=root / "upload.epub",
        original_dir=root / "original",
        working_dir=root / "working",
        output_path=root / "translated.epub",
    )
