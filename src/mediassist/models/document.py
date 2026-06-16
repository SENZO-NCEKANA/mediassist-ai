"""Models describing source documents and OCR output."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from mediassist.models.quality import QualityReport


class OCRSource(str, Enum):
    """How a document's text was obtained."""

    PDFPLUMBER = "pdfplumber"  # native text layer extracted directly
    VISION = "vision"          # vision-OCR fallback used
    NONE = "none"             # nothing usable could be extracted


class DocumentType(str, Enum):
    """The supported clinical document types (spec)."""

    ADMISSION_NOTE = "admission_note"
    NURSING_NOTE = "nursing_note"
    ICU_CHART = "icu_chart"
    LAB_REPORT = "lab_report"
    RADIOLOGY_REPORT = "radiology_report"
    MEDICATION_CHART = "medication_chart"
    REFERRAL_LETTER = "referral_letter"
    DISCHARGE_NOTE = "discharge_note"
    UNKNOWN = "unknown"


class ExtractedDocument(BaseModel):
    """The text extracted from one source document, plus provenance."""

    document_id: str
    text: str
    source: OCRSource
    page_count: int
    quality: QualityReport
    doc_type: DocumentType = DocumentType.UNKNOWN

    @property
    def has_text(self) -> bool:
        return bool(self.text.strip())
