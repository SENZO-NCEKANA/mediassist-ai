"""OCR pipeline: native PDF text extraction with a vision-OCR fallback."""

from mediassist.ocr.pipeline import OCRPipeline, VisionOCR, extract_pdfplumber
from mediassist.ocr.quality import QualityReport, assess_quality

__all__ = [
    "OCRPipeline",
    "VisionOCR",
    "extract_pdfplumber",
    "QualityReport",
    "assess_quality",
]
