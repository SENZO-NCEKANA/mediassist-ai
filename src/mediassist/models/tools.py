"""Output models for the clinical tools (drug interaction, lab reference, escalation)."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class InteractionSeverity(str, Enum):
    NONE = "NONE"
    MINOR = "MINOR"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"
    CONTRAINDICATED = "CONTRAINDICATED"


class DrugInteractionResult(BaseModel):
    drug_a: str
    drug_b: str
    interaction_found: bool
    severity: InteractionSeverity
    recommendation: str

    @property
    def is_severe(self) -> bool:
        return self.severity in (
            InteractionSeverity.SEVERE,
            InteractionSeverity.CONTRAINDICATED,
        )


class LabFlag(str, Enum):
    NORMAL = "NORMAL"
    LOW = "LOW"
    HIGH = "HIGH"
    CRITICAL_LOW = "CRITICAL_LOW"
    CRITICAL_HIGH = "CRITICAL_HIGH"
    UNKNOWN = "UNKNOWN"


class LabInterpretation(BaseModel):
    """Describes a lab value vs its reference range. NEVER a diagnosis."""

    name: str
    value: float | None
    unit: str | None
    reference_low: float | None
    reference_high: float | None
    flag: LabFlag
    description: str

    @property
    def is_critical(self) -> bool:
        return self.flag in (LabFlag.CRITICAL_LOW, LabFlag.CRITICAL_HIGH)

    @property
    def is_abnormal(self) -> bool:
        return self.flag not in (LabFlag.NORMAL, LabFlag.UNKNOWN)


class EscalationDecision(BaseModel):
    escalation_required: bool
    reasons: list[str] = []

    @property
    def reason(self) -> str:
        return "; ".join(self.reasons)
