from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.core.job_store import JobStore
from app.core.models_catalog import get_models, model_exists
from app.schemas import JobCreateResponse, JobStatusResponse

router = APIRouter()
store = JobStore()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/models")
def list_models():
    return get_models()


@router.post("/jobs", response_model=JobCreateResponse)
async def create_job(
    model_id: str = Form(...),
    product_brief: str = Form(...),
    style_brief: str | None = Form(None),
    video: UploadFile = File(...),
):
    if not model_exists(model_id):
        raise HTTPException(status_code=404, detail="Seçilen model bulunamadı.")

    if not store.validate_video_name(video.filename or ""):
        raise HTTPException(status_code=400, detail="Desteklenmeyen video formatı.")

    extension = Path(video.filename or "input.mp4").suffix.lower()
    job = store.create_job(
        model_id=model_id,
        product_brief=product_brief,
        style_brief=style_brief,
        source_extension=extension,
    )

    source_path = Path(job.source_video_path)
    source_path.write_bytes(await video.read())

    return JobCreateResponse(job=job)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job_status(job_id: str):
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    return job


@router.post("/jobs/{job_id}/simulate-complete", response_model=JobStatusResponse)
def simulate_complete(job_id: str):
    job = store.simulate_complete(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    return job
