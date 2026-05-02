"""
AI Structuring Module — Organizes extracted text into structured chapters.
"""
import re
from typing import List, Dict, Optional
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


@dataclass
class Chapter:
    number: int
    title: str
    contents: List[Dict]
    summary: Optional[str] = None


@dataclass
class StructuredDocument:
    title: str
    chapters: List[Chapter]
    total_frames: int
    total_duration: float


class AIStructurer:
    def __init__(self, output_mode: str = "cleaned"):
        self.output_mode = output_mode

    def structure_content(self, ocr_results: List[Dict], video_title: str = "Untitled") -> StructuredDocument:
        if not ocr_results:
            return StructuredDocument(title=video_title, chapters=[], total_frames=0, total_duration=0.0)
        deduplicated = self._remove_duplicates(ocr_results)
        chapters = self._detect_chapters(deduplicated)
        if self.output_mode == "cleaned":
            chapters = self._clean_chapters(chapters)
        elif self.output_mode == "summarized":
            chapters = self._summarize_chapters(chapters)
        doc_title = self._generate_title(chapters, video_title)
        total_duration = max((r.get("timestamp", 0) for r in ocr_results), default=0.0)
        return StructuredDocument(title=doc_title, chapters=chapters, total_frames=len(ocr_results), total_duration=total_duration)

    def _remove_duplicates(self, results):
        """Remove only near-exact duplicate text. Keep empty frames (diagrams/images)."""
        if not results:
            return []
        dedup = [results[0]]
        for i in range(1, len(results)):
            curr = results[i].get("cleaned_text", "").strip()
            prev = dedup[-1].get("cleaned_text", "").strip()
            # Keep frames with no text (might be diagrams/images)
            if not curr and not prev:
                continue  # Skip consecutive empty frames
            if not curr or not prev:
                dedup.append(results[i])  # Keep: one has text, other doesn't
                continue
            # Only skip if >95% identical text (near-exact duplicate)
            if self._similarity(curr, prev) < 0.95:
                dedup.append(results[i])
        logger.info(f"Deduplication: {len(results)} -> {len(dedup)} frames")
        return dedup

    def _similarity(self, t1, t2):
        if not t1 or not t2:
            return 0.0
        w1, w2 = set(t1.lower().split()), set(t2.lower().split())
        if not w1 or not w2:
            return 0.0
        return len(w1 & w2) / len(w1 | w2)

    def _detect_chapters(self, results):
        if not results:
            return []
        chapters, current, title, num = [], [], "Introduction", 1
        for r in results:
            h = r.get("heading", "")
            if h and len(h) > 3 and current and self._similarity(h, title) < 0.5:
                chapters.append(Chapter(number=num, title=title, contents=current))
                num += 1
                title = h
                current = []
            elif h and not current:
                title = h
            current.append(r)
        if current:
            chapters.append(Chapter(number=num, title=title, contents=current))
        if len(chapters) == 1 and len(chapters[0].contents) > 10:
            chapters = self._split(chapters[0])
        return chapters

    def _split(self, chapter):
        cs, chs = chapter.contents, []
        size = max(5, len(cs) // 5)
        for i in range(0, len(cs), size):
            chunk = cs[i:i+size]
            n = len(chs) + 1
            t = next((c["heading"] for c in chunk if c.get("heading")), f"Section {n}")
            chs.append(Chapter(number=n, title=t, contents=chunk))
        return chs

    def _clean_chapters(self, chapters):
        for ch in chapters:
            for c in ch.contents:
                t = re.sub(r'\s+', ' ', c.get("cleaned_text", "")).strip()
                c["cleaned_text"] = t
        return chapters

    def _summarize_chapters(self, chapters):
        for ch in chapters:
            txt = " ".join(c.get("cleaned_text", "") for c in ch.contents)
            sents = [s.strip() for s in re.split(r'[.!?]+', txt) if len(s.strip()) > 20]
            ch.summary = ". ".join(sents[:5]) + "." if sents else ""
        return chapters

    def _generate_title(self, chapters, fallback):
        if chapters and chapters[0].title != "Introduction":
            return chapters[0].title
        return fallback
