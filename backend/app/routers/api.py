import os
import uuid
import shutil
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.models import User, Upload, ProcessingJob, GeneratedPDF, UploadSource, JobStatus
from app.schemas.schemas import (
    UploadResponse, YouTubeUploadRequest, JobCreate, JobResponse, JobStatusResponse,
    PDFResponse, DashboardStats,
)
from app.services.auth import get_current_user
from app import metrics as met

router = APIRouter(prefix="/api", tags=["Uploads & Processing"])

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}


@router.post("/upload", response_model=JobStatusResponse, status_code=status.HTTP_201_CREATED)
async def upload_video(
    file: UploadFile = File(...),
    output_mode: str = Form("cleaned"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload a video file and create a processing job."""
    # Validate extension
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    # Check upload limits
    if current_user.monthly_uploads >= current_user.max_monthly_uploads:
        raise HTTPException(status_code=429, detail="Monthly upload limit reached")

    # Save file
    file_id = str(uuid.uuid4())
    safe_filename = f"{file_id}{ext}"
    user_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(user_dir, exist_ok=True)
    file_path = os.path.join(user_dir, safe_filename)

    file_size = 0
    with open(file_path, "wb") as buffer:
        while chunk := await file.read(1024 * 1024):  # 1MB chunks
            buffer.write(chunk)
            file_size += len(chunk)

    # Create upload record
    upload = Upload(
        user_id=current_user.id,
        filename=safe_filename,
        original_filename=file.filename or "unknown",
        file_path=file_path,
        file_size=file_size,
        mime_type=file.content_type,
        source_type=UploadSource.FILE.value,
    )
    db.add(upload)
    await db.flush()

    # Create processing job
    job = ProcessingJob(
        upload_id=upload.id,
        output_mode=output_mode,
        status=JobStatus.PENDING.value,
    )
    db.add(job)

    # Increment upload counter
    current_user.monthly_uploads += 1
    await db.commit()
    await db.refresh(upload)
    await db.refresh(job)

    # ── metrics ──
    met.UPLOADS_TOTAL.labels(source_type="file").inc()
    met.UPLOAD_SIZE_BYTES.labels(source_type="file").observe(file_size)
    met.JOBS_CREATED.inc()

    # Trigger background processing
    from app.pipeline.tasks import process_video_task, process_video_inline, CELERY_AVAILABLE
    if CELERY_AVAILABLE and process_video_task:
        try:
            task = process_video_task.delay(str(job.id))
            job.celery_task_id = task.id
            await db.commit()
        except Exception:
            process_video_inline(str(job.id))
    else:
        process_video_inline(str(job.id))

    return JobStatusResponse(
        job=JobResponse.model_validate(job),
        upload=UploadResponse.model_validate(upload),
    )


@router.post("/upload/youtube", response_model=JobStatusResponse, status_code=status.HTTP_201_CREATED)
async def upload_youtube(
    data: YouTubeUploadRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Download a YouTube video and create a processing job."""
    if current_user.monthly_uploads >= current_user.max_monthly_uploads:
        raise HTTPException(status_code=429, detail="Monthly upload limit reached")

    # Create upload record (file will be downloaded by the worker)
    file_id = str(uuid.uuid4())
    user_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(user_dir, exist_ok=True)
    file_path = os.path.join(user_dir, f"{file_id}.mp4")

    upload = Upload(
        user_id=current_user.id,
        filename=f"{file_id}.mp4",
        original_filename=f"youtube_{file_id}.mp4",
        file_path=file_path,
        source_type=UploadSource.YOUTUBE.value,
        youtube_url=data.url,
    )
    db.add(upload)
    await db.flush()

    job = ProcessingJob(
        upload_id=upload.id,
        output_mode=data.output_mode,
        status=JobStatus.PENDING.value,
    )
    db.add(job)
    current_user.monthly_uploads += 1
    await db.commit()
    await db.refresh(upload)
    await db.refresh(job)

    from app.pipeline.tasks import process_video_task, process_video_inline, CELERY_AVAILABLE
    if CELERY_AVAILABLE and process_video_task:
        try:
            task = process_video_task.delay(str(job.id))
            job.celery_task_id = task.id
            await db.commit()
        except Exception:
            process_video_inline(str(job.id))
    else:
        process_video_inline(str(job.id))

    return JobStatusResponse(
        job=JobResponse.model_validate(job),
        upload=UploadResponse.model_validate(upload),
    )


@router.get("/jobs", response_model=list[JobStatusResponse])
async def list_jobs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all processing jobs for the current user."""
    result = await db.execute(
        select(ProcessingJob)
        .join(Upload)
        .where(Upload.user_id == current_user.id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(50)
    )
    jobs = result.scalars().all()

    responses = []
    for job in jobs:
        upload_result = await db.execute(select(Upload).where(Upload.id == job.upload_id))
        upload = upload_result.scalar_one()
        responses.append(JobStatusResponse(
            job=JobResponse.model_validate(job),
            upload=UploadResponse.model_validate(upload),
        ))
    return responses


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get job status by ID."""
    result = await db.execute(
        select(ProcessingJob)
        .join(Upload)
        .where(ProcessingJob.id == job_id)
        .where(Upload.user_id == current_user.id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    upload_result = await db.execute(select(Upload).where(Upload.id == job.upload_id))
    upload = upload_result.scalar_one()
    return JobStatusResponse(
        job=JobResponse.model_validate(job),
        upload=UploadResponse.model_validate(upload),
    )


@router.get("/jobs/{job_id}/content")
async def get_job_content(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get extracted content for a job."""
    from app.schemas.schemas import ExtractedContentResponse
    result = await db.execute(
        select(ProcessingJob).join(Upload)
        .where(ProcessingJob.id == job_id)
        .where(Upload.user_id == current_user.id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    from app.models.models import ExtractedContent
    content_result = await db.execute(
        select(ExtractedContent)
        .where(ExtractedContent.job_id == job.id)
        .order_by(ExtractedContent.frame_number)
    )
    contents = content_result.scalars().all()
    return [ExtractedContentResponse.model_validate(c) for c in contents]


@router.get("/pdfs", response_model=list[PDFResponse])
async def list_pdfs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all generated PDFs."""
    result = await db.execute(
        select(GeneratedPDF)
        .where(GeneratedPDF.user_id == current_user.id)
        .order_by(GeneratedPDF.created_at.desc())
        .limit(50)
    )
    pdfs = result.scalars().all()
    return [PDFResponse.model_validate(p) for p in pdfs]


@router.get("/pdfs/{pdf_id}/download")
async def download_pdf(
    pdf_id: str,
    token: str = None,
    db: AsyncSession = Depends(get_db),
):
    """Download a generated PDF. Accepts JWT via ?token= query param for browser downloads."""
    from fastapi.responses import FileResponse
    from jose import JWTError, jwt as jose_jwt
    from app.config import settings as cfg

    if not token:
        raise HTTPException(status_code=401, detail="Token required. Use ?token=<jwt>")

    # Verify token manually (can't use Depends for query-param auth)
    try:
        payload = jose_jwt.decode(token, cfg.SECRET_KEY, algorithms=[cfg.ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    result = await db.execute(
        select(GeneratedPDF)
        .where(GeneratedPDF.id == pdf_id)
        .where(GeneratedPDF.user_id == user_id)
    )
    pdf = result.scalar_one_or_none()
    if not pdf:
        raise HTTPException(status_code=404, detail="PDF not found")

    if not os.path.exists(pdf.file_path):
        raise HTTPException(status_code=404, detail="PDF file not found on disk")

    return FileResponse(
        pdf.file_path,
        media_type="application/pdf",
        filename=f"{pdf.title}.pdf",
    )


@router.get("/frames/{job_id}/{filename}")
async def serve_frame(
    job_id: str,
    filename: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Serve an extracted frame image."""
    from fastapi.responses import FileResponse
    
    frame_path = os.path.join(settings.FRAMES_DIR, job_id, filename)
    if not os.path.exists(frame_path):
        raise HTTPException(status_code=404, detail="Frame not found")

    return FileResponse(frame_path, media_type="image/jpeg")


@router.get("/dashboard", response_model=DashboardStats)
async def get_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get dashboard statistics for the current user."""
    # Total uploads
    uploads_count = await db.execute(
        select(func.count(Upload.id)).where(Upload.user_id == current_user.id)
    )
    total_uploads = uploads_count.scalar() or 0

    # Total PDFs
    pdfs_count = await db.execute(
        select(func.count(GeneratedPDF.id)).where(GeneratedPDF.user_id == current_user.id)
    )
    total_pdfs = pdfs_count.scalar() or 0

    # Total pages
    pages_sum = await db.execute(
        select(func.coalesce(func.sum(GeneratedPDF.page_count), 0))
        .where(GeneratedPDF.user_id == current_user.id)
    )
    total_pages = pages_sum.scalar() or 0

    # Job counts
    processing = await db.execute(
        select(func.count(ProcessingJob.id))
        .join(Upload)
        .where(Upload.user_id == current_user.id)
        .where(ProcessingJob.status.notin_(["completed", "failed"]))
    )
    processing_count = processing.scalar() or 0

    completed = await db.execute(
        select(func.count(ProcessingJob.id))
        .join(Upload)
        .where(Upload.user_id == current_user.id)
        .where(ProcessingJob.status == "completed")
    )
    completed_count = completed.scalar() or 0

    # Recent uploads
    recent_uploads_result = await db.execute(
        select(Upload)
        .where(Upload.user_id == current_user.id)
        .order_by(Upload.created_at.desc())
        .limit(5)
    )
    recent_uploads = [UploadResponse.model_validate(u) for u in recent_uploads_result.scalars().all()]

    # Recent PDFs
    recent_pdfs_result = await db.execute(
        select(GeneratedPDF)
        .where(GeneratedPDF.user_id == current_user.id)
        .order_by(GeneratedPDF.created_at.desc())
        .limit(5)
    )
    recent_pdfs = [PDFResponse.model_validate(p) for p in recent_pdfs_result.scalars().all()]

    return DashboardStats(
        total_uploads=total_uploads,
        total_pdfs=total_pdfs,
        total_pages_generated=total_pages,
        processing_jobs=processing_count,
        completed_jobs=completed_count,
        recent_uploads=recent_uploads,
        recent_pdfs=recent_pdfs,
    )
