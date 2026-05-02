import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, Float, Text, Boolean, DateTime, ForeignKey, JSON
)
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class UploadSource(str, enum.Enum):
    FILE = "file"
    YOUTUBE = "youtube"


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    DOWNLOADING = "downloading"
    EXTRACTING_FRAMES = "extracting_frames"
    RUNNING_OCR = "running_ocr"
    TRANSCRIBING = "transcribing"
    STRUCTURING = "structuring"
    GENERATING_PDF = "generating_pdf"
    COMPLETED = "completed"
    FAILED = "failed"


class OutputMode(str, enum.Enum):
    RAW = "raw"
    CLEANED = "cleaned"
    SUMMARIZED = "summarized"


def gen_uuid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    monthly_uploads = Column(Integer, default=0)
    max_monthly_uploads = Column(Integer, default=50)

    uploads = relationship("Upload", back_populates="user", cascade="all, delete-orphan")
    pdfs = relationship("GeneratedPDF", back_populates="user", cascade="all, delete-orphan")


class Upload(Base):
    __tablename__ = "uploads"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String(512), nullable=False)
    original_filename = Column(String(512), nullable=False)
    file_path = Column(String(1024), nullable=False)
    file_size = Column(Integer, default=0)
    mime_type = Column(String(128))
    source_type = Column(String(20), default=UploadSource.FILE.value)
    youtube_url = Column(String(1024), nullable=True)
    duration_seconds = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="uploads")
    jobs = relationship("ProcessingJob", back_populates="upload", cascade="all, delete-orphan")


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    upload_id = Column(String(36), ForeignKey("uploads.id", ondelete="CASCADE"), nullable=False)
    celery_task_id = Column(String(255), nullable=True)
    status = Column(String(30), default=JobStatus.PENDING.value)
    progress = Column(Float, default=0.0)
    output_mode = Column(String(20), default=OutputMode.CLEANED.value)
    current_step = Column(String(100), default="Queued")
    error_message = Column(Text, nullable=True)
    total_frames = Column(Integer, default=0)
    extracted_frames = Column(Integer, default=0)
    has_audio = Column(Boolean, default=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    upload = relationship("Upload", back_populates="jobs")
    content = relationship("ExtractedContent", back_populates="job", cascade="all, delete-orphan")
    pdfs = relationship("GeneratedPDF", back_populates="job", cascade="all, delete-orphan")


class ExtractedContent(Base):
    __tablename__ = "extracted_content"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    job_id = Column(String(36), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False)
    frame_number = Column(Integer, nullable=False)
    timestamp_seconds = Column(Float, default=0.0)
    image_path = Column(String(1024), nullable=True)
    raw_ocr_text = Column(Text, default="")
    cleaned_text = Column(Text, default="")
    confidence_score = Column(Float, default=0.0)
    content_type = Column(String(50), default="slide")
    heading = Column(String(512), nullable=True)
    structured_data = Column(JSON, nullable=True)
    transcript_text = Column(Text, nullable=True)
    chapter_number = Column(Integer, default=0)
    chapter_title = Column(String(512), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    job = relationship("ProcessingJob", back_populates="content")


class GeneratedPDF(Base):
    __tablename__ = "generated_pdfs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    job_id = Column(String(36), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(512), nullable=False)
    file_path = Column(String(1024), nullable=False)
    file_size = Column(Integer, default=0)
    page_count = Column(Integer, default=0)
    output_mode = Column(String(20), default=OutputMode.CLEANED.value)
    created_at = Column(DateTime, default=datetime.utcnow)

    job = relationship("ProcessingJob", back_populates="pdfs")
    user = relationship("User", back_populates="pdfs")
