import os
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # Database — defaults to SQLite for easy local dev
    DATABASE_URL: str = "sqlite+aiosqlite:///./viddoc.db"
    DATABASE_URL_SYNC: str = "sqlite:///./viddoc.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Storage
    UPLOAD_DIR: str = "./storage/uploads"
    FRAMES_DIR: str = "./storage/frames"
    PDF_DIR: str = "./storage/pdfs"
    MAX_UPLOAD_SIZE_MB: int = 2048

    # Processing
    FRAME_SAMPLE_RATE: int = 2
    OCR_LANGUAGES: str = "en"
    WHISPER_MODEL: str = "base"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8000,http://localhost:5173"

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

# Ensure storage directories exist
for directory in [settings.UPLOAD_DIR, settings.FRAMES_DIR, settings.PDF_DIR]:
    os.makedirs(directory, exist_ok=True)
