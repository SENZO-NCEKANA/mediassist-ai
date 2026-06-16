"""Patient identification fields (all evidence-gated)."""

from __future__ import annotations

from pydantic import BaseModel

from mediassist.models.evidence import Field


class PatientInfo(BaseModel):
    """Patient demographics. Every value must be backed by source evidence."""

    name: Field
    age: Field
    gender: Field
    mrn: Field

    @classmethod
    def empty(cls) -> PatientInfo:
        return cls(
            name=Field.missing(),
            age=Field.missing(),
            gender=Field.missing(),
            mrn=Field.missing(),
        )
