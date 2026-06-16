"""Heuristic quality check for extracted text.

Decides whether native PDF text extraction produced something usable, or whether
the vision-OCR fallback should be tried. The heuristics are intentionally simple
and conservative: a scanned PDF typically yields little or no text layer (low
chars-per-page, many empty pages), and garbled extraction yields a low ratio of
alphabetic characters.
"""

from __future__ import annotations

from collections.abc import Sequence

from mediassist.models.quality import QualityReport

__all__ = [
    "QualityReport",
    "assess_quality",
    "MIN_CHARS_PER_PAGE",
    "MIN_ALPHA_RATIO",
    "MAX_EMPTY_PAGE_RATIO",
]

# Tunable thresholds. Conservative defaults — when in doubt, fall back to vision.
MIN_CHARS_PER_PAGE = 25.0
MIN_ALPHA_RATIO = 0.45
MAX_EMPTY_PAGE_RATIO = 0.5


def assess_quality(
    pages: Sequence[str],
    *,
    min_chars_per_page: float = MIN_CHARS_PER_PAGE,
    min_alpha_ratio: float = MIN_ALPHA_RATIO,
    max_empty_page_ratio: float = MAX_EMPTY_PAGE_RATIO,
) -> QualityReport:
    """Assess per-page extracted text and decide if it is usable as-is."""
    page_count = len(pages)
    joined = "".join(pages)
    total_chars = len(joined.strip())

    non_space = [c for c in joined if not c.isspace()]
    alpha_count = sum(1 for c in non_space if c.isalpha())
    alpha_ratio = (alpha_count / len(non_space)) if non_space else 0.0

    empty_pages = sum(1 for p in pages if not p.strip())
    chars_per_page = (total_chars / page_count) if page_count else 0.0

    reasons: list[str] = []
    if page_count == 0:
        reasons.append("no pages")
    if total_chars == 0:
        reasons.append("no text extracted")
    if page_count and chars_per_page < min_chars_per_page:
        reasons.append(
            f"low text density ({chars_per_page:.1f} < {min_chars_per_page} chars/page)"
        )
    if non_space and alpha_ratio < min_alpha_ratio:
        reasons.append(
            f"low alphabetic ratio ({alpha_ratio:.2f} < {min_alpha_ratio})"
        )
    if page_count and (empty_pages / page_count) > max_empty_page_ratio:
        reasons.append(
            f"too many empty pages ({empty_pages}/{page_count})"
        )

    return QualityReport(
        pages=page_count,
        total_chars=total_chars,
        chars_per_page=round(chars_per_page, 2),
        alpha_ratio=round(alpha_ratio, 3),
        empty_pages=empty_pages,
        acceptable=not reasons,
        reasons=reasons,
    )
