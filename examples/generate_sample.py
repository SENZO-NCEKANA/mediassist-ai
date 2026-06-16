"""Generate a synthetic admission-note PDF for testing.

All data is FICTIONAL. Produces examples/sample_admission_note.pdf — a single
page with text laid out line by line so pdfplumber extracts it natively (no
vision OCR needed). The content deliberately includes warfarin + aspirin (severe
interaction) and a critical creatinine to exercise escalation.

Run:  python examples/generate_sample.py
"""

from __future__ import annotations

from pathlib import Path

LINES = [
    "GENERAL HOSPITAL - ADMISSION NOTE",
    "",
    "Patient Name: Thandi Mokoena",
    "Age: 67    Gender: Female    MRN: GH-2026-004417",
    "Ward: Internal Medicine B    Attending Physician: Dr. S. Naidoo",
    "Admission Date: 2026-06-02    Discharge Date: 2026-06-09",
    "",
    "Primary Diagnosis: Community-acquired pneumonia",
    "Secondary Diagnoses: Atrial fibrillation; Chronic kidney disease stage 3",
    "",
    "Procedures: Chest radiograph performed on admission.",
    "",
    "Medications:",
    "- Warfarin 5 mg daily (continued from home medication)",
    "- Aspirin 75 mg daily (continued from home medication)",
    "- Amoxicillin-clavulanate 875/125 mg twice daily (newly started)",
    "",
    "Laboratory Results:",
    "- Creatinine: 450 umol/L",
    "- Potassium: 4.2 mmol/L",
    "- White cell count: 14.5 x10^9/L",
    "",
    "Follow-up Plan:",
    "- Cardiology clinic review in 2 weeks for atrial fibrillation.",
    "- Repeat renal function in 1 week.",
    "",
    "Pending: Blood culture results outstanding at time of writing.",
]


def build_pdf(lines: list[str]) -> bytes:
    def esc(s: str) -> bytes:
        s = s.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        return s.encode("latin-1", errors="replace")

    # Build a content stream: one text object, move down 16pt per line.
    content = b"BT /F1 11 Tf 72 760 Td 14 TL\n"
    for i, line in enumerate(lines):
        if i > 0:
            content += b"T*\n"
        content += b"(" + esc(line) + b") Tj\n"
    content += b"ET"

    bodies = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n"
        + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]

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
    out_path = Path(__file__).parent / "sample_admission_note.pdf"
    out_path.write_bytes(build_pdf(LINES))
    print(f"Wrote {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
