"""
VidDoc AI — Prometheus Metrics Module
--------------------------------------
Centralised metrics for full pipeline observability.
Import `metrics` anywhere and call the counters/histograms/gauges.
"""

from prometheus_client import (
    Counter, Histogram, Gauge, Info, Summary,
    CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST,
)

# ─── shared registry ────────────────────────────────────────────
REGISTRY = CollectorRegistry(auto_describe=True)

# ─── application info ───────────────────────────────────────────
APP_INFO = Info(
    "viddoc", "VidDoc AI application metadata", registry=REGISTRY
)
APP_INFO.info({
    "version": "1.0.0",
    "service": "viddoc-ai",
})

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HTTP LAYER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
HTTP_REQUEST_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
    registry=REGISTRY,
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30],
    registry=REGISTRY,
)
HTTP_ACTIVE_REQUESTS = Gauge(
    "http_active_requests",
    "Currently in-flight HTTP requests",
    registry=REGISTRY,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# UPLOAD METRICS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
UPLOADS_TOTAL = Counter(
    "viddoc_uploads_total",
    "Total uploads received",
    ["source_type"],  # "file" | "youtube"
    registry=REGISTRY,
)
UPLOAD_SIZE_BYTES = Histogram(
    "viddoc_upload_size_bytes",
    "Upload file size in bytes",
    ["source_type"],
    buckets=[1e5, 5e5, 1e6, 5e6, 1e7, 5e7, 1e8, 5e8, 1e9],
    registry=REGISTRY,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# JOB / PIPELINE METRICS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
JOBS_CREATED = Counter(
    "viddoc_jobs_created_total",
    "Total processing jobs created",
    registry=REGISTRY,
)
JOBS_COMPLETED = Counter(
    "viddoc_jobs_completed_total",
    "Jobs that finished successfully",
    registry=REGISTRY,
)
JOBS_FAILED = Counter(
    "viddoc_jobs_failed_total",
    "Jobs that failed",
    ["stage"],  # which stage failed
    registry=REGISTRY,
)
JOBS_IN_PROGRESS = Gauge(
    "viddoc_jobs_in_progress",
    "Jobs currently processing",
    registry=REGISTRY,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PIPELINE STAGE DURATIONS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PIPELINE_STAGE_DURATION = Histogram(
    "viddoc_pipeline_stage_duration_seconds",
    "Time spent in each pipeline stage",
    ["stage"],
    # stages: youtube_download, frame_extraction, ocr, transcription, structuring, pdf_generation
    buckets=[0.5, 1, 2, 5, 10, 30, 60, 120, 300, 600, 1800],
    registry=REGISTRY,
)
PIPELINE_TOTAL_DURATION = Histogram(
    "viddoc_pipeline_total_duration_seconds",
    "Total end-to-end pipeline duration",
    buckets=[5, 10, 30, 60, 120, 300, 600, 1800, 3600],
    registry=REGISTRY,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# YOUTUBE DOWNLOAD
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
YOUTUBE_DOWNLOADS = Counter(
    "viddoc_youtube_downloads_total",
    "YouTube videos downloaded",
    ["status"],  # "success" | "failed"
    registry=REGISTRY,
)
YOUTUBE_DOWNLOAD_SIZE = Histogram(
    "viddoc_youtube_download_size_bytes",
    "Downloaded YouTube video size",
    buckets=[1e6, 5e6, 1e7, 5e7, 1e8, 5e8],
    registry=REGISTRY,
)
YOUTUBE_VIDEO_DURATION = Histogram(
    "viddoc_youtube_video_duration_seconds",
    "Duration of downloaded YouTube videos",
    buckets=[30, 60, 120, 300, 600, 1800, 3600],
    registry=REGISTRY,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FRAME EXTRACTION
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FRAMES_EXTRACTED = Counter(
    "viddoc_frames_extracted_total",
    "Total unique frames extracted",
    registry=REGISTRY,
)
FRAMES_PER_VIDEO = Histogram(
    "viddoc_frames_per_video",
    "Number of frames extracted per video",
    buckets=[1, 3, 5, 10, 20, 50, 100, 200, 500],
    registry=REGISTRY,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# OCR METRICS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
OCR_FRAMES_PROCESSED = Counter(
    "viddoc_ocr_frames_processed_total",
    "Total frames processed by OCR",
    registry=REGISTRY,
)
OCR_FRAME_DURATION = Histogram(
    "viddoc_ocr_frame_duration_seconds",
    "Time to OCR a single frame",
    buckets=[0.1, 0.5, 1, 2, 5, 10, 30],
    registry=REGISTRY,
)
OCR_CONFIDENCE = Histogram(
    "viddoc_ocr_confidence",
    "OCR confidence score distribution",
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
    registry=REGISTRY,
)
OCR_TEXT_LENGTH = Histogram(
    "viddoc_ocr_text_length_chars",
    "Length of extracted OCR text per frame",
    buckets=[0, 10, 50, 100, 500, 1000, 5000],
    registry=REGISTRY,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TRANSCRIPTION
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TRANSCRIPTION_RUNS = Counter(
    "viddoc_transcription_runs_total",
    "Whisper transcription runs",
    ["status"],
    registry=REGISTRY,
)
TRANSCRIPTION_SEGMENTS = Counter(
    "viddoc_transcription_segments_total",
    "Total transcript segments produced",
    registry=REGISTRY,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PDF GENERATION
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PDFS_GENERATED = Counter(
    "viddoc_pdfs_generated_total",
    "Total PDFs generated",
    registry=REGISTRY,
)
PDF_SIZE_BYTES = Histogram(
    "viddoc_pdf_size_bytes",
    "Generated PDF file size",
    buckets=[1e4, 5e4, 1e5, 5e5, 1e6, 5e6, 1e7],
    registry=REGISTRY,
)
PDF_PAGE_COUNT = Histogram(
    "viddoc_pdf_page_count",
    "Number of pages in generated PDFs",
    buckets=[1, 2, 3, 5, 10, 20, 50, 100],
    registry=REGISTRY,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SYSTEM GAUGES
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ACTIVE_THREADS = Gauge(
    "viddoc_active_processing_threads",
    "Number of active background processing threads",
    registry=REGISTRY,
)


def get_metrics() -> bytes:
    """Return serialised Prometheus metrics for scraping."""
    return generate_latest(REGISTRY)


def get_content_type() -> str:
    return CONTENT_TYPE_LATEST
