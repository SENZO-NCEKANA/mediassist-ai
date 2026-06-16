"""The OCR pipeline.

    PDF bytes
       │  pdfplumber (native text layer)
       ▼
    quality check  ──acceptable──▶  use extracted text  (source = pdfplumber)
       │ not acceptable
       ▼
    vision-OCR fallback (claude-opus-4-8)  ──text──▶  use it  (source = vision)
       │ still empty / unavailable
       ▼
    return whatever little was extracted  (source = none)

The pdfplumber extractor and the vision step are both injectable so the decision
logic is fully unit-testable without a real PDF parser or network access.
"""

from __future__ import annotations

import base64
import io
from collections.abc import Callable

from pydantic import BaseModel

from mediassist.llm.client import LLMClient, LLMError
from mediassist.models.document import ExtractedDocument, OCRSource
from mediassist.ocr.quality import QualityReport, assess_quality

# An extractor maps raw PDF bytes to a list of per-page text strings.
TextExtractor = Callable[[bytes], list[str]]

_VISION_SYSTEM = (
    "You are a verbatim OCR transcriber for clinical documents. "
    "Transcribe the document's text EXACTLY as it appears. "
    "Do not summarise, interpret, correct, translate, or add anything. "
    "Preserve line breaks and the reading order. "
    "If the document is unreadable, return an empty string."
)


class OCRText(BaseModel):
    """Schema for the vision-OCR structured response."""

    text: str


def extract_pdfplumber(data: bytes) -> list[str]:
    """Extract per-page text from a PDF using pdfplumber (native text layer)."""
    import pdfplumber  # local import keeps module import-light

    pages: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")
    return pages


class VisionOCR:
    """Vision-based OCR fallback backed by an :class:`LLMClient`."""

    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def transcribe(self, *, data: bytes, media_type: str = "application/pdf") -> str:
        """Transcribe a document image/PDF to text. Returns "" on failure."""
        b64 = base64.standard_b64encode(data).decode("ascii")
        if media_type.startswith("image/"):
            source_block = {
                "type": "image",
                "source": {"type": "base64", "media_type": media_type, "data": b64},
            }
        else:
            source_block = {
                "type": "document",
                "source": {"type": "base64", "media_type": "application/pdf", "data": b64},
            }

        result = self._llm.extract(
            system=_VISION_SYSTEM,
            user_content=[
                source_block,
                {"type": "text", "text": "Transcribe this document verbatim."},
            ],
            schema=OCRText,
        )
        return result.parsed.text


class OCRPipeline:
    """Runs native extraction, assesses quality, and falls back to vision OCR."""

    def __init__(
        self,
        extractor: TextExtractor = extract_pdfplumber,
        vision: VisionOCR | None = None,
    ) -> None:
        self._extractor = extractor
        self._vision = vision

    @classmethod
    def default(cls) -> OCRPipeline:
        """Pipeline with the real pdfplumber extractor and a live vision fallback."""
        return cls(extractor=extract_pdfplumber, vision=VisionOCR(LLMClient.default()))

    def process(
        self,
        *,
        document_id: str,
        data: bytes,
        media_type: str = "application/pdf",
    ) -> ExtractedDocument:
        """Produce an :class:`ExtractedDocument` for one source file."""
        # 1) Native text layer (PDFs only; images go straight to vision).
        if media_type == "application/pdf":
            pages = self._extractor(data)
        else:
            pages = []
        quality: QualityReport = assess_quality(pages)

        if quality.acceptable:
            return ExtractedDocument(
                document_id=document_id,
                text="\n\n".join(pages).strip(),
                source=OCRSource.PDFPLUMBER,
                page_count=quality.pages,
                quality=quality,
            )

        # 2) Vision fallback.
        if self._vision is not None:
            try:
                vision_text = self._vision.transcribe(data=data, media_type=media_type)
            except LLMError:
                vision_text = ""
            if vision_text.strip():
                return ExtractedDocument(
                    document_id=document_id,
                    text=vision_text.strip(),
                    source=OCRSource.VISION,
                    page_count=quality.pages,
                    quality=quality,
                )

        # 3) Nothing usable — keep whatever little was extracted, flagged as NONE.
        return ExtractedDocument(
            document_id=document_id,
            text="\n\n".join(pages).strip(),
            source=OCRSource.NONE,
            page_count=quality.pages,
            quality=quality,
        )
