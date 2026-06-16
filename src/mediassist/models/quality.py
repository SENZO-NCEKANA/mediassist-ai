"""OCR quality metrics model.

Lives in the models layer (not ocr) so domain models can embed it without the
ocr package depending back on them. The ocr layer depends on models, never the
reverse.
"""

from __future__ import annotations

from pydantic import BaseModel


class QualityReport(BaseModel):
    """Metrics describing extraction quality and the accept/fallback decision."""

    pages: int
    total_chars: int
    chars_per_page: float
    alpha_ratio: float
    empty_pages: int
    acceptable: bool
    reasons: list[str]
