import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4

from app.schemas import JobStatusResponse

ROOT_DIR = Path(__file__).resolve().parents[2]
UPLOADS_DIR = ROOT_DIR / "storage" / "uploads"
OUTPUTS_DIR = ROOT_DIR / "storage" / "outputs"
JOBS_DIR = ROOT_DIR / "storage" / "jobs"

SUPPORTED_VIDEO_SUFFIXES = {".mp4", ".mov", ".webm", ".mkv"}


class JobStore:
    def __init__(self) -> None:
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
        JOBS_DIR.mkdir(parents=True, exist_ok=True)

    def validate_video_name(self, file_name: str) -> bool:
        return Path(file_name).suffix.lower() in SUPPORTED_VIDEO_SUFFIXES

    def create_job(
        self,
        model_id: str,
        product_brief: str,
        style_brief: Optional[str],
        source_extension: str,
    ) -> JobStatusResponse:
        now = datetime.now(timezone.utc)
        job_id = str(uuid4())
        source_file = UPLOADS_DIR / f"{job_id}{source_extension}"
        output_file = OUTPUTS_DIR / f"{job_id}.mp4"

        job = JobStatusResponse(
            id=job_id,
            status="queued",
            model_id=model_id,
            product_brief=product_brief,
            style_brief=style_brief,
            source_video_path=str(source_file),
            output_video_path=str(output_file),
            created_at=now,
            updated_at=now,
        )
        self._save_job(job)
        return job

    def get_job(self, job_id: str) -> Optional[JobStatusResponse]:
        job_file = JOBS_DIR / f"{job_id}.json"
        if not job_file.exists():
            return None

        data = json.loads(job_file.read_text(encoding="utf-8"))
        return JobStatusResponse(**data)

    def update_status(self, job_id: str, status: str) -> Optional[JobStatusResponse]:
        job = self.get_job(job_id)
        if job is None:
            return None
        job.status = status  # type: ignore[assignment]
        job.updated_at = datetime.now(timezone.utc)
        self._save_job(job)
        return job

    def simulate_complete(self, job_id: str) -> Optional[JobStatusResponse]:
        job = self.get_job(job_id)
        if job is None:
            return None

        source = Path(job.source_video_path)
        output = Path(job.output_video_path or "")
        if source.exists() and output:
            shutil.copyfile(source, output)

        job.status = "completed"
        job.updated_at = datetime.now(timezone.utc)
        self._save_job(job)
        return job

    def _save_job(self, job: JobStatusResponse) -> None:
        job_file = JOBS_DIR / f"{job.id}.json"
        job_file.write_text(job.model_dump_json(indent=2), encoding="utf-8")
