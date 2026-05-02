from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


# ─── Auth ────────────────────────────────────────────────
class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    is_active: bool
    monthly_uploads: int
    max_monthly_uploads: int
    created_at: datetime
    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ─── Uploads ─────────────────────────────────────────────
class YouTubeUploadRequest(BaseModel):
    url: str = Field(min_length=10, max_length=1024)
    output_mode: str = "cleaned"


class UploadResponse(BaseModel):
    id: str
    filename: str
    original_filename: str
    file_size: int
    source_type: str
    youtube_url: Optional[str] = None
    duration_seconds: Optional[float] = None
    created_at: datetime
    class Config:
        from_attributes = True


# ─── Jobs ────────────────────────────────────────────────
class JobCreate(BaseModel):
    upload_id: str
    output_mode: str = "cleaned"


class JobResponse(BaseModel):
    id: str
    upload_id: str
    status: str
    progress: float
    output_mode: str
    current_step: str
    total_frames: int
    extracted_frames: int
    has_audio: bool
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    class Config:
        from_attributes = True


class JobStatusResponse(BaseModel):
    job: JobResponse
    upload: UploadResponse


# ─── Content ─────────────────────────────────────────────
class ExtractedContentResponse(BaseModel):
    id: str
    frame_number: int
    timestamp_seconds: float
    image_path: Optional[str] = None
    raw_ocr_text: str
    cleaned_text: str
    confidence_score: float
    content_type: str
    heading: Optional[str] = None
    transcript_text: Optional[str] = None
    chapter_number: int
    chapter_title: Optional[str] = None
    created_at: datetime
    class Config:
        from_attributes = True


class ChapterResponse(BaseModel):
    chapter_number: int
    chapter_title: str
    content_count: int
    contents: List[ExtractedContentResponse]


# ─── PDFs ────────────────────────────────────────────────
class PDFResponse(BaseModel):
    id: str
    job_id: str
    title: str
    file_size: int
    page_count: int
    output_mode: str
    created_at: datetime
    class Config:
        from_attributes = True


# ─── Dashboard ───────────────────────────────────────────
class DashboardStats(BaseModel):
    total_uploads: int
    total_pdfs: int
    total_pages_generated: int
    processing_jobs: int
    completed_jobs: int
    recent_uploads: List[UploadResponse]
    recent_pdfs: List[PDFResponse]
