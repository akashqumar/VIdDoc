# 📄 VidDoc AI

**AI-powered Video to Structured PDF Converter**

Convert educational and technical videos into high-quality, searchable, structured PDF documents — automatically.

---

## 🚀 Features

- **Video Upload** — MP4, MOV, MKV, AVI, WebM support up to 2GB
- **YouTube URL** — Paste any YouTube link and process it
- **Smart Frame Extraction** — Scene detection, adaptive sampling, duplicate filtering
- **Advanced OCR** — EasyOCR with preprocessing, heading/bullet/code detection
- **AI Structuring** — Chapters, deduplication, cleaning, summarization
- **Whisper Transcription** — Audio-to-text aligned with slides
- **Professional PDFs** — Table of contents, embedded images, code blocks, timestamps
- **Auth System** — JWT signup/login with usage limits
- **Background Processing** — Celery + Redis async task queue
- **Real-time Progress** — Live status updates via polling

---

## 🏗️ Architecture

```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐
│   Frontend   │────▶│  FastAPI API  │────▶│  PostgreSQL  │
│  HTML/JS/CSS │     │   + Auth      │     │   Database   │
└─────────────┘     └──────┬───────┘     └──────────────┘
                           │
                    ┌──────▼───────┐     ┌──────────────┐
                    │    Redis     │────▶│ Celery Worker │
                    │  Task Queue  │     │  Processing   │
                    └──────────────┘     └──────┬───────┘
                                                │
                              ┌─────────────────┼───────────────┐
                              │                 │               │
                        ┌─────▼─────┐    ┌─────▼─────┐  ┌─────▼─────┐
                        │  OpenCV   │    │  EasyOCR  │  │  Whisper  │
                        │  Frames   │    │   Text    │  │  Audio    │
                        └───────────┘    └───────────┘  └───────────┘
                                                │
                                         ┌──────▼──────┐
                                         │  ReportLab  │
                                         │  PDF Gen    │
                                         └─────────────┘
```

---

## 📂 Project Structure

```
ocr/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI entry point
│   │   ├── config.py          # Settings & env vars
│   │   ├── database.py        # SQLAlchemy async setup
│   │   ├── models/            # Database models
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── routers/           # API endpoints
│   │   ├── services/          # Auth & business logic
│   │   ├── pipeline/          # Processing pipeline
│   │   │   ├── frame_extractor.py
│   │   │   ├── ocr_engine.py
│   │   │   ├── structurer.py
│   │   │   ├── transcript.py
│   │   │   ├── pdf_generator.py
│   │   │   └── tasks.py       # Celery tasks
│   │   └── utils/
│   ├── celery_worker.py
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── css/styles.css
│   └── js/
│       ├── api.js             # API client
│       ├── auth.js            # Auth module
│       └── app.js             # SPA controller
├── docker-compose.yml
├── Dockerfile.backend
├── Dockerfile.worker
├── .env.example
└── README.md
```

---

## 🛠️ Quick Start

### Option 1: Docker (Recommended)

```bash
# Clone and configure
cp .env.example .env

# Start all services
docker-compose up --build

# Open http://localhost:8000
```

### Option 2: Local Development

```bash
# 1. Start PostgreSQL and Redis (via Docker or local installs)
docker run -d --name viddoc-db -e POSTGRES_DB=viddoc_db -e POSTGRES_USER=viddoc -e POSTGRES_PASSWORD=viddoc_pass -p 5432:5432 postgres:15-alpine
docker run -d --name viddoc-redis -p 6379:6379 redis:7-alpine

# 2. Install Python dependencies
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Configure environment
cp ../.env.example ../.env

# 4. Start the API server
cd backend
PYTHONPATH=. uvicorn app.main:app --reload --port 8000

# 5. Start Celery worker (separate terminal)
cd backend
PYTHONPATH=. celery -A celery_worker.celery_app worker --loglevel=info

# 6. Open http://localhost:8000
```

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/signup` | Create account |
| POST | `/api/auth/login` | Login |
| GET | `/api/auth/me` | Get current user |
| POST | `/api/upload` | Upload video file |
| POST | `/api/upload/youtube` | Process YouTube URL |
| GET | `/api/jobs` | List processing jobs |
| GET | `/api/jobs/{id}` | Get job status |
| GET | `/api/jobs/{id}/content` | Get extracted content |
| GET | `/api/pdfs` | List generated PDFs |
| GET | `/api/pdfs/{id}/download` | Download PDF |
| GET | `/api/dashboard` | Dashboard stats |
| GET | `/api/health` | Health check |
| GET | `/metrics` | Prometheus metrics |

---

## 📊 Observability (Prometheus & Grafana)

The pipeline comes with a built-in, end-to-end observability stack.

### Starting the Monitoring Stack

The observability stack (Prometheus & Grafana) is integrated directly into the main `docker-compose.yml` file and automatically starts with the backend application.

```bash
# Start all services (Backend, DB, Redis, Worker, Prometheus, Grafana)
docker-compose up -d --build
```

### Accessing Dashboards

1. Navigate to **[http://localhost:3000](http://localhost:3000)**
2. Default login: `admin` / `admin`
3. The **VidDoc AI — Pipeline Observability** dashboard is automatically provisioned and ready.

### Metrics Tracked

- **HTTP Metrics**: Request rates, endpoint latency (p50/p95), in-flight requests.
- **Pipeline Durations**: Fine-grained timings for each stage (Download, Extraction, OCR, Transcription, Structuring, PDF).
- **OCR Details**: Frames per second, OCR confidence scores, and text extraction length.
- **YouTube Insights**: Success vs Failure rates, downloaded file sizes.
- **PDF Tracking**: Generated PDF sizes, page counts.
- **Redis Stats**: Memory usage, connection counts, and commands via the included Redis Exporter dashboard.

---

## 🔧 Configuration

All settings via environment variables (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | — | PostgreSQL connection (async) |
| `REDIS_URL` | — | Redis connection |
| `SECRET_KEY` | — | JWT signing key |
| `MAX_UPLOAD_SIZE_MB` | 2048 | Max upload size |
| `OCR_LANGUAGES` | en | Comma-separated language codes |
| `WHISPER_MODEL` | base | Whisper model size |
| `FRAME_SAMPLE_RATE` | 2 | Default sample rate |

---

## 🧠 Processing Pipeline

1. **Frame Extraction** — OpenCV with scene change detection
2. **OCR** — EasyOCR with image preprocessing (CLAHE, denoising, sharpening)
3. **Content Detection** — Headings, bullets, code, tables
4. **Transcript** — Whisper audio transcription + frame alignment
5. **AI Structuring** — Chapter detection, deduplication, summarization
6. **PDF Generation** — ReportLab with TOC, embedded images, styled chapters

---

## 📄 License

MIT
