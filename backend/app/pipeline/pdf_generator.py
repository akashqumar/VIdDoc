"""
PDF Generation Engine — Creates professional structured PDFs with ReportLab.
"""
import os
from datetime import datetime
from typing import List, Dict, Optional
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak,
    Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
import logging

logger = logging.getLogger(__name__)

# Brand colors
PRIMARY = colors.HexColor("#6C5CE7")
SECONDARY = colors.HexColor("#0984E3")
DARK = colors.HexColor("#2D3436")
LIGHT_BG = colors.HexColor("#F8F9FA")
ACCENT = colors.HexColor("#00B894")


class PDFGenerator:
    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        self.styles = self._create_styles()

    def _create_styles(self):
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(
            'DocTitle', parent=styles['Title'], fontSize=28, textColor=PRIMARY,
            spaceAfter=30, alignment=TA_CENTER, fontName='Helvetica-Bold'
        ))
        styles.add(ParagraphStyle(
            'ChapterTitle', parent=styles['Heading1'], fontSize=20,
            textColor=PRIMARY, spaceBefore=24, spaceAfter=12,
            fontName='Helvetica-Bold', borderWidth=0, borderPadding=0,
            leftIndent=0
        ))
        styles.add(ParagraphStyle(
            'SectionHeading', parent=styles['Heading2'], fontSize=14,
            textColor=SECONDARY, spaceBefore=16, spaceAfter=8,
            fontName='Helvetica-Bold'
        ))
        styles.add(ParagraphStyle(
            'BodyText2', parent=styles['BodyText'], fontSize=11,
            textColor=DARK, leading=16, alignment=TA_JUSTIFY,
            spaceAfter=8
        ))
        styles.add(ParagraphStyle(
            'BulletItem', parent=styles['BodyText'], fontSize=11,
            textColor=DARK, leading=16, leftIndent=20,
            bulletIndent=10, spaceAfter=4
        ))
        styles.add(ParagraphStyle(
            'CodeBlock', parent=styles['Code'], fontSize=9,
            textColor=colors.HexColor("#E8E8E8"), backColor=colors.HexColor("#2D3436"),
            leftIndent=10, rightIndent=10, spaceBefore=8, spaceAfter=8,
            leading=14
        ))
        styles.add(ParagraphStyle(
            'Timestamp', parent=styles['Normal'], fontSize=9,
            textColor=colors.HexColor("#636E72"), alignment=TA_LEFT,
            spaceAfter=4, fontName='Helvetica-Oblique'
        ))
        styles.add(ParagraphStyle(
            'Summary', parent=styles['BodyText'], fontSize=11,
            textColor=colors.HexColor("#2D3436"), backColor=colors.HexColor("#DFE6E9"),
            leftIndent=15, rightIndent=15, spaceBefore=10, spaceAfter=10,
            leading=16, borderWidth=1, borderColor=SECONDARY, borderPadding=10
        ))
        return styles

    @staticmethod
    def _safe(text: str) -> str:
        """Escape XML special chars for ReportLab's Paragraph parser."""
        if not text:
            return ""
        return (
            text.replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&#39;')
        )

    def generate(self, document, output_filename: str = None) -> str:
        if not output_filename:
            safe_title = "".join(c if c.isalnum() or c in " -_" else "" for c in document.title)
            output_filename = f"{safe_title[:60]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        filepath = os.path.join(self.output_dir, output_filename)

        doc = SimpleDocTemplate(
            filepath, pagesize=A4,
            rightMargin=50, leftMargin=50,
            topMargin=60, bottomMargin=50
        )

        story = []

        # Title page
        story.append(Spacer(1, 100))
        story.append(Paragraph(self._safe(document.title), self.styles['DocTitle']))
        story.append(Spacer(1, 20))
        story.append(HRFlowable(width="60%", thickness=2, color=PRIMARY, spaceAfter=20))
        
        meta = f"Generated on {datetime.now().strftime('%B %d, %Y at %H:%M')}"
        meta += f"<br/>Total frames analyzed: {document.total_frames}"
        meta += f"<br/>Duration: {document.total_duration:.0f}s"
        story.append(Paragraph(meta, self.styles['Timestamp']))
        story.append(Spacer(1, 30))

        # Table of Contents
        if document.chapters:
            story.append(Paragraph("Table of Contents", self.styles['ChapterTitle']))
            story.append(Spacer(1, 10))
            for ch in document.chapters:
                toc_text = f"{ch.number}. {self._safe(ch.title)} ({len(ch.contents)} slides)"
                story.append(Paragraph(toc_text, self.styles['BodyText2']))
            story.append(PageBreak())

        # Chapters
        for chapter in document.chapters:
            story.append(Paragraph(f"Chapter {chapter.number}: {self._safe(chapter.title)}", self.styles['ChapterTitle']))
            story.append(HRFlowable(width="100%", thickness=1, color=SECONDARY, spaceAfter=12))

            if chapter.summary:
                story.append(Paragraph(f"<b>Summary:</b> {self._safe(chapter.summary)}", self.styles['Summary']))
                story.append(Spacer(1, 10))

            for content in chapter.contents:
                ts = content.get("timestamp", 0)
                story.append(Paragraph(f"⏱ {self._format_time(ts)}", self.styles['Timestamp']))

                # Include frame image if available
                img_path = content.get("image_path", "")
                if img_path and os.path.exists(img_path):
                    try:
                        img = Image(img_path, width=5*inch, height=3*inch)
                        img.hAlign = 'CENTER'
                        story.append(img)
                        story.append(Spacer(1, 8))
                    except Exception:
                        pass

                heading = content.get("heading", "")
                if heading:
                    story.append(Paragraph(self._safe(heading), self.styles['SectionHeading']))

                text = content.get("cleaned_text", content.get("raw_ocr_text", ""))
                if text:
                    # Check for bullets
                    bullets = content.get("bullet_points", [])
                    if bullets:
                        for b in bullets:
                            story.append(Paragraph(f"• {self._safe(b)}", self.styles['BulletItem']))
                    else:
                        for para in text.split('\n\n'):
                            if para.strip():
                                story.append(Paragraph(self._safe(para.strip()), self.styles['BodyText2']))

                    # Code blocks
                    codes = content.get("code_blocks", [])
                    for code in codes:
                        safe_code = self._safe(code)
                        story.append(Paragraph(f"<pre>{safe_code}</pre>", self.styles['CodeBlock']))

                # Transcript
                transcript = content.get("transcript_text", "")
                if transcript:
                    story.append(Paragraph(f"<i>🎤 {self._safe(transcript)}</i>", self.styles['Timestamp']))

                story.append(Spacer(1, 16))
                story.append(HRFlowable(width="40%", thickness=0.5, color=colors.HexColor("#DFE6E9"), spaceAfter=12))

            story.append(PageBreak())

        # Build PDF
        try:
            doc.build(story)
            file_size = os.path.getsize(filepath)
            logger.info(f"PDF generated: {filepath} ({file_size} bytes)")
            return filepath
        except Exception as e:
            logger.error(f"PDF generation failed: {e}")
            raise

    def _format_time(self, seconds: float) -> str:
        m, s = divmod(int(seconds), 60)
        h, m = divmod(m, 60)
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"
