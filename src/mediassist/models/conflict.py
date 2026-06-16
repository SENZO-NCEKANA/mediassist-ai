"""Conflict detection models (cross-record mismatches)."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Conflict(BaseModel):
    conflict_detected: bool
    severity: Severity
    details: str
    requires_escalation: bool = False


class ConflictReport(BaseModel):
    conflicts: list[Conflict] = []

    @property
    def requires_escalation(self) -> bool:
        return any(c.requires_escalation for c in self.conflicts)
