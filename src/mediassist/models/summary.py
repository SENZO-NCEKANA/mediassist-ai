"""The discharge summary draft model."""

from __future__ import annotations

from pydantic import BaseModel


class DischargeSummaryDraft(BaseModel):
    """The rendered draft plus flags surfaced for the clinician.

    ``markdown`` is the human-facing draft. ``has_missing`` and
    ``escalation_required`` let callers (API/CLI) react without re-parsing.
    """

    markdown: str
    has_missing: bool = False
    escalation_required: bool = False
