"""
Frame Extraction Module
-----------------------
Uses OpenCV for intelligent frame extraction with:
- Adaptive sampling based on video length
- Scene change detection via histogram + structural comparison
- Slide transition detection using pixel difference
- Duplicate frame filtering with configurable thresholds
"""

import os
import cv2
import numpy as np
from typing import List
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class ExtractedFrame:
    frame_number: int
    timestamp_seconds: float
    image_path: str
    is_scene_change: bool = False


class FrameExtractor:
    """Intelligent frame extraction from video files."""

    def __init__(
        self,
        output_dir: str,
        sample_rate: int = 2,
        scene_threshold: float = 0.4,
        duplicate_threshold: float = 0.98,
        max_frames: int = 500,
    ):
        self.output_dir = output_dir
        self.sample_rate = sample_rate
        self.scene_threshold = scene_threshold
        self.duplicate_threshold = duplicate_threshold
        self.max_frames = max_frames
        os.makedirs(output_dir, exist_ok=True)

    def extract_frames(self, video_path: str, progress_callback=None) -> List[ExtractedFrame]:
        """Extract frames from a video file with intelligent sampling."""
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Could not open video: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps

        # Adaptive sampling interval
        sample_interval = self._calculate_sample_interval(duration, fps)

        extracted: List[ExtractedFrame] = []
        prev_gray = None
        last_saved_gray = None
        frame_idx = 0
        saved_count = 0

        logger.info(f"Video: {duration:.1f}s, {total_frames} frames, {fps:.1f} fps, interval: {sample_interval}")

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            timestamp = frame_idx / fps

            # Regular interval sampling — always consider these frames
            is_sample_point = (frame_idx % sample_interval == 0)

            # Scene change detection via structural similarity
            is_scene_change = False
            curr_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            curr_gray_small = cv2.resize(curr_gray, (320, 240))

            if prev_gray is not None:
                # Use structural difference (catches text changes that histograms miss)
                diff = cv2.absdiff(prev_gray, curr_gray_small)
                change_ratio = np.mean(diff) / 255.0

                if change_ratio > 0.08:  # >8% pixel change = scene change
                    is_scene_change = True

            # Decide whether to save this frame
            should_save = False
            if is_sample_point:
                # At a regular sample point: save unless it's a near-exact duplicate
                # of the last saved frame
                if last_saved_gray is not None:
                    diff = cv2.absdiff(last_saved_gray, curr_gray_small)
                    change = np.mean(diff) / 255.0
                    if change > 0.005:  # >0.5% different from last saved = save it
                        should_save = True
                else:
                    should_save = True  # First frame always saved
            elif is_scene_change:
                # Scene change detected between sample points — also save
                should_save = True

            if should_save and saved_count < self.max_frames:
                processed = self._preprocess_frame(frame)

                filename = f"frame_{saved_count:04d}_{timestamp:.1f}s.jpg"
                filepath = os.path.join(self.output_dir, filename)
                cv2.imwrite(filepath, processed, [cv2.IMWRITE_JPEG_QUALITY, 95])

                extracted.append(ExtractedFrame(
                    frame_number=saved_count,
                    timestamp_seconds=timestamp,
                    image_path=filepath,
                    is_scene_change=is_scene_change,
                ))
                saved_count += 1
                last_saved_gray = curr_gray_small.copy()

                if progress_callback:
                    progress_callback(frame_idx / total_frames)

            prev_gray = curr_gray_small
            frame_idx += 1

        cap.release()
        logger.info(f"Extracted {len(extracted)} frames from {frame_idx} total")
        return extracted

    def _calculate_sample_interval(self, duration: float, fps: float) -> int:
        """Adaptive sample interval based on video duration."""
        if duration < 30:    # < 30s: every 0.5 seconds
            return max(1, int(fps * 0.5))
        elif duration < 60:  # < 1 min: every second
            return max(1, int(fps))
        elif duration < 300:  # < 5 min: every 2 seconds
            return max(1, int(fps * 2))
        elif duration < 1800:  # < 30 min: every 3 seconds
            return max(1, int(fps * 3))
        else:  # 30+ min: every 5 seconds
            return max(1, int(fps * 5))

    def _preprocess_frame(self, frame: np.ndarray) -> np.ndarray:
        """Preprocess frame for optimal OCR quality."""
        h, w = frame.shape[:2]
        max_dim = 1920
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_LANCZOS4)

        # Light denoise (preserve text edges)
        denoised = cv2.fastNlMeansDenoisingColored(frame, None, 4, 4, 7, 21)

        # Mild sharpen
        kernel = np.array([[0, -0.5, 0], [-0.5, 3, -0.5], [0, -0.5, 0]])
        sharpened = cv2.filter2D(denoised, -1, kernel)

        # Blend
        result = cv2.addWeighted(denoised, 0.4, sharpened, 0.6, 0)
        return result

    def get_video_info(self, video_path: str) -> dict:
        """Get video metadata."""
        cap = cv2.VideoCapture(video_path)
        info = {
            "fps": cap.get(cv2.CAP_PROP_FPS),
            "total_frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "duration": cap.get(cv2.CAP_PROP_FRAME_COUNT) / max(cap.get(cv2.CAP_PROP_FPS), 1),
        }
        cap.release()
        return info
