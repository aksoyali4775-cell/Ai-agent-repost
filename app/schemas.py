from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ModelCard(BaseModel):
    id: str
    name: str
    gender: Literal["female", "male"]
    style_note: str


class JobStatusResponse(BaseModel):
    id: str
    status: Literal["queued", "processing", "completed", "failed"]
    model_id: str
    product_brief: str
    style_brief: Optional[str] = None
    source_video_path: str
    output_video_path: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class JobCreateResponse(BaseModel):
    message: str = Field(default="Video alındı, iş kuyruğa eklendi.")
    job: JobStatusResponse
