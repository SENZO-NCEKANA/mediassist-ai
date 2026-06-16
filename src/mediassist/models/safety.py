"""Safety validation models. Warnings are never suppressed."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class SafetyCategory(str, Enum):
    MISSING_DIAGNOSIS = "MISSING_DIAGNOSIS"
    MISSING_MEDICATION_REASON = "MISSING_MEDICATION_REASON"
    MISSING_FOLLOW_UP = "MISSING_FOLLOW_UP"
    CONTRADICTION = "CONTRADICTION"
    PENDING_INVESTIGATION = "PENDING_INVESTIGATION"
    OTHER = "OTHER"


class SafetyFlag(BaseModel):
    category: SafetyCategory
    detail: str
    requires_escalation: bool = False


class SafetyReport(BaseModel):
    flags: list[SafetyFlag] = []

    @property
    def requires_escalation(self) -> bool:
        return any(f.requires_escalation for f in self.flags)

    def pending_investigations(self) -> list[SafetyFlag]:
        return [
            f for f in self.flags
            if f.category == SafetyCategory.PENDING_INVESTIGATION
        ]
