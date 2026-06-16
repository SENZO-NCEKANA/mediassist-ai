"""Manual smoke test for the LIVE vision-OCR path.

Makes one real Anthropic API call. Requires ANTHROPIC_API_KEY (via .env).
Forces the vision fallback by feeding the pipeline an extractor that returns no
native text, so the PDF is sent to claude-opus-4-8 for transcription.

Run:  python scripts/smoke_vision_ocr.py
"""

from __future__ import annotations

from mediassist.llm.client import LLMClient
from mediassist.ocr.pipeline import OCRPipeline, VisionOCR


def build_minimal_pdf(text: str) -> bytes:
    esc = text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    bodies = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    ]
    content = b"BT /F1 18 Tf 72 700 Td (" + esc.encode("latin-1") + b") Tj ET"
    bodies.append(
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n"
        + content + b"\nendstream"
    )
    bodies.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for i, body in enumerate(bodies, start=1):
        offsets.append(len(out))
        out += str(i).encode() + b" 0 obj\n" + body + b"\nendobj\n"
    xref_pos = len(out)
    size = len(bodies) + 1
    out += b"xref\n0 " + str(size).encode() + b"\n0000000000 65535 f \n"
    for off in offsets:
        out += ("%010d 00000 n \n" % off).encode()
    out += b"trailer\n<< /Size " + str(size).encode() + b" /Root 1 0 R >>\n"
    out += b"startxref\n" + str(xref_pos).encode() + b"\n%%EOF"
    return bytes(out)


def main() -> None:
    pdf = build_minimal_pdf("DISCHARGE SUMMARY DRAFT Patient stable Dx pneumonia")
    # Force the vision fallback by returning no native text.
    pipe = OCRPipeline(
        extractor=lambda _data: [""],
        vision=VisionOCR(LLMClient.default()),
    )
    doc = pipe.process(document_id="smoke", data=pdf)
    print("source     :", doc.source.value)
    print("page_count :", doc.page_count)
    print("text       :", repr(doc.text))


if __name__ == "__main__":
    main()
