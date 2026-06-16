"""Medication reconciliation models.

A medication change is only asserted when supported by source evidence; otherwise
it is classified ``REASON_UNCLEAR``. The system never infers changes.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from mediassist.models.evidence import Evidence


class MedicationClassification(str, Enum):
    NEW = "NEW"
    STOPPED = "STOPPED"
    DOSE_CHANGED = "DOSE_CHANGED"
    CONTINUED = "CONTINUED"
    REASON_UNCLEAR = "REASON_UNCLEAR"


class MedicationRecord(BaseModel):
    """One reconciled medication: name, change classification, supporting evidence."""

    medication: str
    classification: MedicationClassification
    evidence: Evidence | None = None

    @property
    def is_supported(self) -> bool:
        """A classification is supported only with verifiable evidence."""
        return self.evidence is not None and self.evidence.is_verifiable


class MedicationReconciliation(BaseModel):
    medications: list[MedicationRecord] = []
