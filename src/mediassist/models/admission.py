"""Admission/discharge administrative fields (all evidence-gated)."""

from __future__ import annotations

from pydantic import BaseModel

from mediassist.models.evidence import Field


class AdmissionInfo(BaseModel):
    """Admission details. Every value must be backed by source evidence."""

    admission_date: Field
    discharge_date: Field
    ward: Field
    attending_physician: Field

    @classmethod
    def empty(cls) -> AdmissionInfo:
        return cls(
            admission_date=Field.missing(),
            discharge_date=Field.missing(),
            ward=Field.missing(),
            attending_physician=Field.missing(),
        )
