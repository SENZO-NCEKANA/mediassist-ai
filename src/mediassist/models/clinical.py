"""Clinical content extracted from the record (diagnoses, procedures, labs, plan).

Every leaf datum is a :class:`Field`, so nothing renders without source evidence.
"""

from __future__ import annotations

from pydantic import BaseModel

from mediassist.models.admission import AdmissionInfo
from mediassist.models.evidence import Field
from mediassist.models.patient import PatientInfo


class Diagnoses(BaseModel):
    primary: Field
    secondary: list[Field] = []


class Procedures(BaseModel):
    surgeries: list[Field] = []
    interventions: list[Field] = []


class LabValue(BaseModel):
    """One laboratory result. Reference range / flag are added by the Lab tool."""

    name: Field
    value: Field
    unit: Field


class FollowUpPlan(BaseModel):
    clinic_visits: list[Field] = []
    specialist_referrals: list[Field] = []


class ClinicalExtraction(BaseModel):
    """The full structured extraction produced by the Clinical Extraction agent."""

    patient: PatientInfo
    admission: AdmissionInfo
    diagnoses: Diagnoses
    procedures: Procedures
    labs: list[LabValue] = []
    follow_up: FollowUpPlan

    @classmethod
    def empty(cls) -> ClinicalExtraction:
        return cls(
            patient=PatientInfo.empty(),
            admission=AdmissionInfo.empty(),
            diagnoses=Diagnoses(primary=Field.missing()),
            procedures=Procedures(),
            labs=[],
            follow_up=FollowUpPlan(),
        )
