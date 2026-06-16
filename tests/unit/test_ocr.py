"""Tests for the OCR pipeline: quality heuristic, fallback decision, real extraction."""

from __future__ import annotations

from mediassist.models.document import OCRSource
from mediassist.ocr.pipeline import OCRPipeline, extract_pdfplumber
from mediassist.ocr.quality import assess_quality


# --- Quality heuristic --------------------------------------------------------


def test_quality_accepts_clean_text() -> None:
    pages = ["Admission Note. Patient seen in ED. Diagnosis: pneumonia. Plan: antibiotics."]
    report = assess_quality(pages)
    assert report.acceptable is True
    assert report.reasons == []


def test_quality_rejects_empty() -> None:
    report = assess_quality(["", ""])
    assert report.acceptable is False
    assert any("no text" in r or "empty" in r for r in report.reasons)


def test_quality_rejects_low_density() -> None:
    report = assess_quality(["x"])  # 1 char on a page
    assert report.acceptable is False
    assert any("density" in r for r in report.reasons)


def test_quality_rejects_garbled_low_alpha() -> None:
    # Lots of symbols / digits, few letters — typical of bad OCR or scans.
    report = assess_quality(["####### 12 @@@ ^^^ %%% 34 ||| ~~~ 56 ()()() 78 ::::"])
    assert report.acceptable is False
    assert any("alphabetic" in r for r in report.reasons)


def test_quality_rejects_too_many_empty_pages() -> None:
    pages = ["Some real readable clinical text here on page one.", "", "", ""]
    report = assess_quality(pages)
    assert report.acceptable is False
    assert any("empty pages" in r for r in report.reasons)


# --- Pipeline fallback decision (with fakes) ----------------------------------


class _FakeVision:
    def __init__(self, text: str) -> None:
        self.text = text
        self.called = False

    def transcribe(self, *, data: bytes, media_type: str = "application/pdf") -> str:
        self.called = True
        return self.text


def test_pipeline_uses_pdfplumber_when_quality_good() -> None:
    good = ["This is a clean admission note with plenty of readable clinical text."]
    vision = _FakeVision("SHOULD NOT BE USED")
    pipe = OCRPipeline(extractor=lambda _data: good, vision=vision)  # type: ignore[arg-type]

    doc = pipe.process(document_id="d1", data=b"%PDF-fake")

    assert doc.source == OCRSource.PDFPLUMBER
    assert "admission note" in doc.text
    assert vision.called is False


def test_pipeline_falls_back_to_vision_when_quality_bad() -> None:
    vision = _FakeVision("Vision transcribed text: Discharge summary.")
    pipe = OCRPipeline(extractor=lambda _data: [""], vision=vision)  # type: ignore[arg-type]

    doc = pipe.process(document_id="d2", data=b"%PDF-fake")

    assert vision.called is True
    assert doc.source == OCRSource.VISION
    assert doc.text == "Vision transcribed text: Discharge summary."


def test_pipeline_returns_none_source_when_vision_empty() -> None:
    vision = _FakeVision("")  # vision also fails
    pipe = OCRPipeline(extractor=lambda _data: [""], vision=vision)  # type: ignore[arg-type]

    doc = pipe.process(document_id="d3", data=b"%PDF-fake")

    assert doc.source == OCRSource.NONE
    assert doc.has_text is False


def test_pipeline_none_source_when_no_vision_configured() -> None:
    pipe = OCRPipeline(extractor=lambda _data: [""], vision=None)  # type: ignore[arg-type]
    doc = pipe.process(document_id="d4", data=b"%PDF-fake")
    assert doc.source == OCRSource.NONE


def test_pipeline_image_skips_pdfplumber_and_uses_vision() -> None:
    vision = _FakeVision("text from image")
    # extractor must NOT be called for images
    def _boom(_data: bytes) -> list[str]:
        raise AssertionError("pdfplumber should not run on images")

    pipe = OCRPipeline(extractor=_boom, vision=vision)
    doc = pipe.process(document_id="d5", data=b"\x89PNG", media_type="image/png")

    assert doc.source == OCRSource.VISION
    assert doc.text == "text from image"


# --- Real pdfplumber extraction (offline, no network) -------------------------


def _build_minimal_pdf(text: str) -> bytes:
    """Construct a minimal valid single-page PDF with a Helvetica text run."""
    esc = text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    bodies = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    ]
    content = b"BT /F1 24 Tf 72 700 Td (" + esc.encode("latin-1") + b") Tj ET"
    bodies.append(b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream")
    bodies.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for i, body in enumerate(bodies, start=1):
        offsets.append(len(out))
        out += str(i).encode() + b" 0 obj\n" + body + b"\nendobj\n"

    xref_pos = len(out)
    size = len(bodies) + 1
    out += b"xref\n0 " + str(size).encode() + b"\n"
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += ("%010d 00000 n \n" % off).encode()
    out += b"trailer\n<< /Size " + str(size).encode() + b" /Root 1 0 R >>\n"
    out += b"startxref\n" + str(xref_pos).encode() + b"\n%%EOF"
    return bytes(out)


def test_real_pdfplumber_extracts_text() -> None:
    pdf = _build_minimal_pdf("Discharge Summary Draft")
    pages = extract_pdfplumber(pdf)
    assert len(pages) == 1
    assert "Discharge Summary" in pages[0]


def test_real_pipeline_end_to_end_pdfplumber() -> None:
    pdf = _build_minimal_pdf(
        "Admission Note Patient stable Diagnosis pneumonia Plan oral antibiotics"
    )
    pipe = OCRPipeline()  # real extractor, no vision needed
    doc = pipe.process(document_id="real-1", data=pdf)
    assert doc.source == OCRSource.PDFPLUMBER
    assert "Admission Note" in doc.text
    assert doc.page_count == 1
