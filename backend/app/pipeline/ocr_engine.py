"""
OCR Pipeline Module
-------------------
Multi-engine OCR with:
- EasyOCR for fast extraction
- Image preprocessing for better accuracy
- Content type detection (slides, code, tables)
- Heading/paragraph/bullet detection
"""

import os
import re
import cv2
import numpy as np
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)

# Lazy-load EasyOCR to avoid slow imports
_reader = None


def get_ocr_reader(languages: List[str] = None):
    """Get or create a global EasyOCR reader."""
    global _reader
    if _reader is None:
        import easyocr
        langs = languages or ["en"]
        logger.info(f"Initializing EasyOCR with languages: {langs}")
        _reader = easyocr.Reader(langs, gpu=False)
    return _reader


@dataclass
class OCRResult:
    raw_text: str
    cleaned_text: str
    confidence: float
    content_type: str  # slide, code, table, diagram, handwritten
    heading: Optional[str] = None
    paragraphs: List[str] = field(default_factory=list)
    bullet_points: List[str] = field(default_factory=list)
    code_blocks: List[str] = field(default_factory=list)
    structured_data: Dict = field(default_factory=dict)


class OCRPipeline:
    """Multi-stage OCR pipeline for extracting structured text from frames."""

    def __init__(self, languages: List[str] = None):
        self.languages = languages or ["en"]

    def process_frame(self, image_path: str) -> OCRResult:
        """Run the full OCR pipeline on a single frame."""
        # Load and preprocess
        image = cv2.imread(image_path)
        if image is None:
            return OCRResult(raw_text="", cleaned_text="", confidence=0.0, content_type="unknown")

        # Enhance for OCR
        enhanced = self._enhance_for_ocr(image)

        # Run EasyOCR
        reader = get_ocr_reader(self.languages)
        results = reader.readtext(enhanced, detail=1, paragraph=False)

        if not results:
            return OCRResult(raw_text="", cleaned_text="", confidence=0.0, content_type="empty")

        # Extract text and confidence
        raw_lines = []
        confidences = []
        bboxes = []
        for bbox, text, conf in results:
            raw_lines.append(text)
            confidences.append(conf)
            bboxes.append(bbox)

        raw_text = "\n".join(raw_lines)
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        # Detect content type
        content_type = self._detect_content_type(raw_text, bboxes, image.shape)

        # Structure the text
        heading = self._detect_heading(raw_lines, bboxes)
        paragraphs = self._extract_paragraphs(raw_lines, bboxes)
        bullet_points = self._extract_bullets(raw_lines)
        code_blocks = self._extract_code(raw_lines)

        # Clean the text
        cleaned_text = self._clean_text(raw_text, content_type)

        return OCRResult(
            raw_text=raw_text,
            cleaned_text=cleaned_text,
            confidence=avg_confidence,
            content_type=content_type,
            heading=heading,
            paragraphs=paragraphs,
            bullet_points=bullet_points,
            code_blocks=code_blocks,
            structured_data={
                "line_count": len(raw_lines),
                "word_count": len(raw_text.split()),
                "has_heading": heading is not None,
                "has_bullets": len(bullet_points) > 0,
                "has_code": len(code_blocks) > 0,
            },
        )

    def process_batch(self, image_paths: List[str], progress_callback=None) -> List[OCRResult]:
        """Process multiple frames in batch."""
        results = []
        for i, path in enumerate(image_paths):
            try:
                result = self.process_frame(path)
                results.append(result)
            except Exception as e:
                logger.error(f"OCR error on {path}: {e}")
                results.append(OCRResult(
                    raw_text="", cleaned_text="", confidence=0.0, content_type="error"
                ))
            if progress_callback:
                progress_callback((i + 1) / len(image_paths))
        return results

    def _enhance_for_ocr(self, image: np.ndarray) -> np.ndarray:
        """Enhance image for better OCR accuracy."""
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Adaptive threshold to handle varying lighting
        # Use bilateral filter to preserve edges while denoising
        filtered = cv2.bilateralFilter(gray, 11, 17, 17)

        # CLAHE for contrast enhancement
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(filtered)

        # Slight sharpening
        kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
        sharpened = cv2.filter2D(enhanced, -1, kernel)

        return sharpened

    def _detect_content_type(self, text: str, bboxes: list, shape: tuple) -> str:
        """Classify the content type based on text patterns and layout."""
        text_lower = text.lower()

        # Code detection
        code_indicators = ["def ", "class ", "import ", "function", "const ", "var ", "let ",
                           "if (", "for (", "while ", "return ", "{", "}", "=>", "//", "/*", "#include"]
        code_score = sum(1 for ind in code_indicators if ind in text_lower)
        if code_score >= 3:
            return "code"

        # Table detection (look for aligned columns)
        lines = text.split("\n")
        if len(lines) > 2:
            tab_count = sum(1 for line in lines if "\t" in line or "  " in line)
            pipe_count = sum(1 for line in lines if "|" in line)
            if tab_count > len(lines) * 0.5 or pipe_count > len(lines) * 0.3:
                return "table"

        # Bullet/list detection
        bullet_patterns = [r"^[\-\•\*\→\►]", r"^\d+[\.\)]", r"^[a-z][\.\)]"]
        bullet_lines = sum(
            1 for line in lines
            if any(re.match(pat, line.strip()) for pat in bullet_patterns)
        )
        if bullet_lines > len(lines) * 0.4:
            return "slide"

        # Low text density = diagram
        if len(text.strip()) < 20:
            return "diagram"

        return "slide"

    def _detect_heading(self, lines: List[str], bboxes: list) -> Optional[str]:
        """Detect the main heading from the first few lines."""
        if not lines:
            return None

        # First non-empty line with reasonable length is likely a heading
        for i, line in enumerate(lines[:5]):
            stripped = line.strip()
            if 3 < len(stripped) < 100 and not stripped.startswith(("-", "•", "*")):
                # Check if it's likely a title (shorter, at the top)
                if len(stripped.split()) <= 12:
                    return stripped
        return None

    def _extract_paragraphs(self, lines: List[str], bboxes: list) -> List[str]:
        """Group lines into paragraphs based on spatial proximity."""
        if not lines:
            return []

        paragraphs = []
        current = []

        for line in lines:
            stripped = line.strip()
            if not stripped:
                if current:
                    paragraphs.append(" ".join(current))
                    current = []
            else:
                current.append(stripped)

        if current:
            paragraphs.append(" ".join(current))

        return paragraphs

    def _extract_bullets(self, lines: List[str]) -> List[str]:
        """Extract bullet points from text."""
        bullet_patterns = [
            r"^[\-\•\*\→\►]\s*(.+)",
            r"^\d+[\.\)]\s*(.+)",
            r"^[a-z][\.\)]\s*(.+)",
        ]
        bullets = []
        for line in lines:
            for pattern in bullet_patterns:
                match = re.match(pattern, line.strip())
                if match:
                    bullets.append(match.group(1).strip())
                    break
        return bullets

    def _extract_code(self, lines: List[str]) -> List[str]:
        """Extract code blocks from text."""
        code_indicators = ["def ", "class ", "import ", "function ", "const ", "var ", "let ",
                           "return ", "if (", "for (", "while (", "=>", "//", "#"]
        code_lines = []
        in_code = False

        for line in lines:
            is_code_line = any(ind in line for ind in code_indicators)
            if is_code_line:
                in_code = True
                code_lines.append(line)
            elif in_code and line.strip():
                code_lines.append(line)
            else:
                in_code = False

        if code_lines:
            return ["\n".join(code_lines)]
        return []

    def _clean_text(self, text: str, content_type: str) -> str:
        """Clean OCR noise from extracted text."""
        if not text:
            return ""

        # Remove common OCR artifacts
        cleaned = text
        cleaned = re.sub(r'[^\w\s\-\.\,\;\:\!\?\(\)\[\]\{\}\#\@\&\*\+\=\/\\\'\"<>|~`%$^]', '', cleaned)
        
        # Fix common OCR mistakes
        cleaned = re.sub(r'\s+', ' ', cleaned)
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)

        # Remove very short noise lines
        lines = cleaned.split('\n')
        cleaned_lines = [line for line in lines if len(line.strip()) > 1 or line.strip() == ""]
        cleaned = '\n'.join(cleaned_lines)

        return cleaned.strip()
