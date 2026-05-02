"""
Celery task — orchestrates the full video processing pipeline.
Falls back to synchronous processing when Celery/Redis are unavailable.
"""
import os
import time as _time
import logging
import threading
from datetime import datetime

from app.config import settings
from app import metrics as m

logger = logging.getLogger(__name__)

# Try to import Celery; if unavailable, create a stub
try:
    from celery import Celery
    celery_app = Celery(
        "viddoc",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_RESULT_BACKEND,
    )
    celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        task_track_started=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        task_soft_time_limit=3600,
        task_time_limit=7200,
    )
    CELERY_AVAILABLE = True
    logger.info("Celery is available")
except ImportError:
    CELERY_AVAILABLE = False
    celery_app = None
    logger.warning("Celery not installed — using inline processing")

# Try to import sync SQLAlchemy
try:
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    _connect_args = {}
    if "sqlite" in settings.DATABASE_URL_SYNC:
        _connect_args["check_same_thread"] = False
    sync_engine = create_engine(
        settings.DATABASE_URL_SYNC,
        connect_args=_connect_args,
        pool_size=1 if "sqlite" in settings.DATABASE_URL_SYNC else 5,
    )
    # Enable WAL for SQLite concurrent reads/writes
    if "sqlite" in settings.DATABASE_URL_SYNC:
        @event.listens_for(sync_engine, "connect")
        def set_sqlite_pragma(dbapi_conn, connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()
    SyncSession = sessionmaker(bind=sync_engine)
except Exception as e:
    logger.error(f"Failed to create sync engine: {e}")
    sync_engine = None
    SyncSession = None


def update_job(session, job, **kwargs):
    for k, v in kwargs.items():
        setattr(job, k, v)
    session.commit()


def _run_pipeline(job_id: str):
    """Full pipeline: frames → OCR → structure → transcript → PDF."""
    from app.models.models import ProcessingJob, Upload, ExtractedContent, GeneratedPDF

    pipeline_start = _time.monotonic()
    m.JOBS_IN_PROGRESS.inc()
    m.ACTIVE_THREADS.inc()

    session = SyncSession()
    try:
        job = session.query(ProcessingJob).get(job_id)
        if not job:
            logger.error(f"Job {job_id} not found")
            return {"error": "Job not found"}

        upload = session.query(Upload).get(job.upload_id)
        video_path = upload.file_path

        update_job(session, job, status="extracting_frames", started_at=datetime.utcnow(),
                   current_step="Starting pipeline...", progress=5.0)

        # --- YouTube download if needed ---
        if upload.source_type == "youtube" and upload.youtube_url:
            update_job(session, job, status="downloading", current_step="Downloading YouTube video...", progress=2.0)
            stage_t0 = _time.monotonic()
            try:
                import yt_dlp
                import glob
                import cv2 as _cv2

                video_base = os.path.splitext(video_path)[0]
                ydl_opts = {
                    "format": "bestvideo[ext=mp4][height<=720]+bestaudio[ext=m4a]/best[ext=mp4][height<=720]/best[ext=mp4]/best",
                    "outtmpl": video_base + ".%(ext)s",
                    "merge_output_format": "mp4",
                    "quiet": True,
                    "no_warnings": True,
                    "js_runtimes": {"nodejs": {}},
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(upload.youtube_url, download=True)
                    upload.original_filename = info.get("title", upload.original_filename)
                    upload.duration_seconds = info.get("duration", 0)

                actual_files = sorted(glob.glob(video_base + ".*"), key=os.path.getsize, reverse=True)
                if actual_files:
                    actual_path = actual_files[0]
                    if actual_path != video_path:
                        os.rename(actual_path, video_path)

                if not os.path.exists(video_path):
                    m.YOUTUBE_DOWNLOADS.labels(status="failed").inc()
                    m.JOBS_FAILED.labels(stage="youtube_download").inc()
                    update_job(session, job, status="failed",
                               error_message="YouTube download completed but file not found")
                    return {"error": "Download file not found"}

                file_size = os.path.getsize(video_path)
                if file_size < 10000:
                    m.YOUTUBE_DOWNLOADS.labels(status="failed").inc()
                    m.JOBS_FAILED.labels(stage="youtube_download").inc()
                    update_job(session, job, status="failed",
                               error_message=f"Downloaded file too small ({file_size} bytes)")
                    return {"error": "Corrupt download"}

                test_cap = _cv2.VideoCapture(video_path)
                can_read = test_cap.isOpened() and test_cap.read()[0]
                test_cap.release()
                if not can_read:
                    m.YOUTUBE_DOWNLOADS.labels(status="failed").inc()
                    m.JOBS_FAILED.labels(stage="youtube_download").inc()
                    update_job(session, job, status="failed",
                               error_message="Downloaded video is unreadable by OpenCV")
                    return {"error": "Unreadable video"}

                upload.file_size = file_size
                upload.file_path = video_path
                session.commit()

                # ── metrics ──
                m.PIPELINE_STAGE_DURATION.labels(stage="youtube_download").observe(_time.monotonic() - stage_t0)
                m.YOUTUBE_DOWNLOADS.labels(status="success").inc()
                m.YOUTUBE_DOWNLOAD_SIZE.observe(file_size)
                m.YOUTUBE_VIDEO_DURATION.observe(upload.duration_seconds or 0)
                logger.info(f"YouTube download OK: {file_size} bytes, {upload.duration_seconds}s")

            except ImportError:
                m.YOUTUBE_DOWNLOADS.labels(status="failed").inc()
                m.JOBS_FAILED.labels(stage="youtube_download").inc()
                update_job(session, job, status="failed",
                           error_message="yt-dlp not installed. Run: pip install yt-dlp")
                return {"error": "yt-dlp not installed"}
            except Exception as e:
                m.YOUTUBE_DOWNLOADS.labels(status="failed").inc()
                m.JOBS_FAILED.labels(stage="youtube_download").inc()
                update_job(session, job, status="failed", error_message=f"Download failed: {str(e)[:300]}")
                return {"error": str(e)}

        if not os.path.exists(video_path):
            m.JOBS_FAILED.labels(stage="file_missing").inc()
            update_job(session, job, status="failed", error_message="Video file not found")
            return {"error": "File not found"}

        # --- Frame Extraction ---
        stage_t0 = _time.monotonic()
        update_job(session, job, status="extracting_frames", current_step="Extracting frames...", progress=10.0)
        from app.pipeline.frame_extractor import FrameExtractor
        frames_dir = os.path.join(settings.FRAMES_DIR, job_id)
        extractor = FrameExtractor(output_dir=frames_dir)

        def frame_progress(p):
            update_job(session, job, progress=10.0 + p * 20.0,
                       current_step=f"Extracting frames ({p*100:.0f}%)")

        frames = extractor.extract_frames(video_path, progress_callback=frame_progress)
        update_job(session, job, total_frames=len(frames), extracted_frames=len(frames), progress=30.0)

        # ── metrics ──
        m.PIPELINE_STAGE_DURATION.labels(stage="frame_extraction").observe(_time.monotonic() - stage_t0)
        m.FRAMES_EXTRACTED.inc(len(frames))
        m.FRAMES_PER_VIDEO.observe(len(frames))
        logger.info(f"Extracted {len(frames)} frames")

        if not frames:
            m.JOBS_FAILED.labels(stage="frame_extraction").inc()
            update_job(session, job, status="failed", error_message="No frames could be extracted from the video")
            return {"error": "No frames extracted"}

        # --- OCR ---
        stage_t0 = _time.monotonic()
        update_job(session, job, status="running_ocr", current_step="Running OCR...", progress=30.0)
        from app.pipeline.ocr_engine import OCRPipeline
        ocr = OCRPipeline(languages=settings.OCR_LANGUAGES.split(","))

        def ocr_progress(p):
            update_job(session, job, progress=30.0 + p * 30.0,
                       current_step=f"OCR processing ({p*100:.0f}%)")

        ocr_results = ocr.process_batch([f.image_path for f in frames], progress_callback=ocr_progress)

        # ── metrics ──
        m.PIPELINE_STAGE_DURATION.labels(stage="ocr").observe(_time.monotonic() - stage_t0)
        m.OCR_FRAMES_PROCESSED.inc(len(ocr_results))
        for r in ocr_results:
            m.OCR_CONFIDENCE.observe(r.confidence)
            m.OCR_TEXT_LENGTH.observe(len(r.cleaned_text or ""))
            m.OCR_FRAME_DURATION.observe((_time.monotonic() - stage_t0) / max(len(ocr_results), 1))
        logger.info(f"OCR completed for {len(ocr_results)} frames")

        # --- Transcript ---
        stage_t0 = _time.monotonic()
        update_job(session, job, status="transcribing", current_step="Checking audio...", progress=60.0)
        aligned = {}
        try:
            from app.pipeline.transcript import TranscriptExtractor
            tx = TranscriptExtractor(model_name=settings.WHISPER_MODEL)
            if tx.has_audio(video_path):
                job.has_audio = True
                session.commit()
                update_job(session, job, current_step="Transcribing audio...")
                audio_path = os.path.join(frames_dir, "audio.wav")
                if tx.extract_audio(video_path, audio_path):
                    transcript_segments = tx.transcribe(audio_path)
                    aligned = tx.align_with_frames(
                        transcript_segments, [f.timestamp_seconds for f in frames]
                    )
                    m.TRANSCRIPTION_RUNS.labels(status="success").inc()
                    m.TRANSCRIPTION_SEGMENTS.inc(len(transcript_segments))
                    if os.path.exists(audio_path):
                        os.remove(audio_path)
        except Exception as e:
            m.TRANSCRIPTION_RUNS.labels(status="skipped").inc()
            logger.warning(f"Transcription skipped: {e}")

        m.PIPELINE_STAGE_DURATION.labels(stage="transcription").observe(_time.monotonic() - stage_t0)
        update_job(session, job, progress=70.0)

        # --- Structure content ---
        stage_t0 = _time.monotonic()
        update_job(session, job, status="structuring", current_step="Structuring content...", progress=70.0)
        content_dicts = []
        for i, (frame, ocr_result) in enumerate(zip(frames, ocr_results)):
            d = {
                "frame_number": frame.frame_number,
                "timestamp": frame.timestamp_seconds,
                "image_path": frame.image_path,
                "raw_ocr_text": ocr_result.raw_text,
                "cleaned_text": ocr_result.cleaned_text,
                "confidence": ocr_result.confidence,
                "content_type": ocr_result.content_type,
                "heading": ocr_result.heading,
                "bullet_points": ocr_result.bullet_points,
                "code_blocks": ocr_result.code_blocks,
                "transcript_text": aligned.get(i, ""),
            }
            content_dicts.append(d)

        from app.pipeline.structurer import AIStructurer
        structurer = AIStructurer(output_mode=job.output_mode)
        document = structurer.structure_content(content_dicts, video_title=upload.original_filename)

        # Save extracted content to DB
        for chapter in document.chapters:
            for content in chapter.contents:
                ec = ExtractedContent(
                    job_id=job.id,
                    frame_number=content["frame_number"],
                    timestamp_seconds=content["timestamp"],
                    image_path=content.get("image_path", ""),
                    raw_ocr_text=content.get("raw_ocr_text", ""),
                    cleaned_text=content.get("cleaned_text", ""),
                    confidence_score=content.get("confidence", 0),
                    content_type=content.get("content_type", "slide"),
                    heading=content.get("heading"),
                    transcript_text=content.get("transcript_text"),
                    chapter_number=chapter.number,
                    chapter_title=chapter.title,
                    structured_data=content.get("structured_data"),
                )
                session.add(ec)
        session.commit()
        m.PIPELINE_STAGE_DURATION.labels(stage="structuring").observe(_time.monotonic() - stage_t0)
        update_job(session, job, progress=85.0)

        # --- PDF Generation ---
        stage_t0 = _time.monotonic()
        update_job(session, job, status="generating_pdf", current_step="Generating PDF...", progress=85.0)
        from app.pipeline.pdf_generator import PDFGenerator
        pdf_gen = PDFGenerator(output_dir=os.path.join(settings.PDF_DIR, str(upload.user_id)))
        pdf_path = pdf_gen.generate(document)

        pdf_size = os.path.getsize(pdf_path)
        page_count = len(document.chapters) + 2
        pdf_record = GeneratedPDF(
            job_id=job.id,
            user_id=upload.user_id,
            title=document.title,
            file_path=pdf_path,
            file_size=pdf_size,
            page_count=page_count,
            output_mode=job.output_mode,
        )
        session.add(pdf_record)

        # ── metrics ──
        m.PIPELINE_STAGE_DURATION.labels(stage="pdf_generation").observe(_time.monotonic() - stage_t0)
        m.PDFS_GENERATED.inc()
        m.PDF_SIZE_BYTES.observe(pdf_size)
        m.PDF_PAGE_COUNT.observe(page_count)

        update_job(session, job, status="completed", progress=100.0,
                   current_step="Complete!", completed_at=datetime.utcnow())

        # ── total pipeline ──
        total_duration = _time.monotonic() - pipeline_start
        m.PIPELINE_TOTAL_DURATION.observe(total_duration)
        m.JOBS_COMPLETED.inc()

        logger.info(f"✅ Job {job_id} completed in {total_duration:.1f}s. PDF: {pdf_path}")
        return {"status": "completed", "pdf_id": str(pdf_record.id)}

    except Exception as e:
        logger.exception(f"Processing failed for job {job_id}")
        m.JOBS_FAILED.labels(stage="unknown").inc()
        try:
            update_job(session, job, status="failed", error_message=str(e)[:500])
        except Exception:
            pass
        return {"error": str(e)}
    finally:
        m.JOBS_IN_PROGRESS.dec()
        m.ACTIVE_THREADS.dec()
        session.close()


def process_video_inline(job_id: str):
    """Run the pipeline in a background thread (no Celery required)."""
    thread = threading.Thread(target=_run_pipeline, args=(job_id,), daemon=True)
    thread.start()
    logger.info(f"Started inline processing thread for job {job_id}")


# Celery task definition (only if Celery is available)
if CELERY_AVAILABLE and celery_app:
    @celery_app.task(bind=True, name="process_video")
    def process_video_task(self, job_id: str):
        return _run_pipeline(job_id)
else:
    process_video_task = None
