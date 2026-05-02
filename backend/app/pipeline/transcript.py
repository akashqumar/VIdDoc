"""
Transcript extraction using Whisper for audio-to-text conversion.
"""
import os
import subprocess
import logging
from typing import Optional, List, Dict

logger = logging.getLogger(__name__)


class TranscriptExtractor:
    def __init__(self, model_name: str = "base"):
        self.model_name = model_name
        self._model = None

    def extract_audio(self, video_path: str, output_path: str) -> bool:
        """Extract audio track from video using ffmpeg."""
        try:
            cmd = [
                "ffmpeg", "-i", video_path, "-vn", "-acodec", "pcm_s16le",
                "-ar", "16000", "-ac", "1", "-y", output_path
            ]
            result = subprocess.run(cmd, capture_output=True, timeout=300)
            return result.returncode == 0 and os.path.exists(output_path)
        except Exception as e:
            logger.error(f"Audio extraction failed: {e}")
            return False

    def transcribe(self, audio_path: str) -> List[Dict]:
        """Transcribe audio using Whisper."""
        try:
            import whisper
            if self._model is None:
                self._model = whisper.load_model(self.model_name)
            result = self._model.transcribe(audio_path, fp16=False)
            segments = []
            for seg in result.get("segments", []):
                segments.append({
                    "start": seg["start"],
                    "end": seg["end"],
                    "text": seg["text"].strip(),
                })
            return segments
        except ImportError:
            logger.warning("Whisper not installed, skipping transcription")
            return []
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return []

    def has_audio(self, video_path: str) -> bool:
        """Check if video has an audio track."""
        try:
            cmd = ["ffprobe", "-i", video_path, "-show_streams",
                   "-select_streams", "a", "-loglevel", "error"]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return len(result.stdout.strip()) > 0
        except Exception:
            return False

    def align_with_frames(self, segments: List[Dict], frame_timestamps: List[float]) -> Dict[int, str]:
        """Align transcript segments with frame timestamps."""
        aligned = {}
        for i, ts in enumerate(frame_timestamps):
            matching = [s["text"] for s in segments if s["start"] <= ts <= s["end"]]
            if matching:
                aligned[i] = " ".join(matching)
        return aligned
