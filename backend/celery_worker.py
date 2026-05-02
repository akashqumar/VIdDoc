"""Celery worker entry point. Run with: celery -A celery_worker.celery_app worker -l info"""
try:
    from app.pipeline.tasks import celery_app
except ImportError:
    print("Celery not installed. Install with: pip install celery[redis] redis")
    celery_app = None
