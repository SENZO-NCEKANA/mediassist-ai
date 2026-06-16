"""Conflict Detection agent."""

from __future__ import annotations

from mediassist.agents.base import BaseAgent
from mediassist.models.conflict import ConflictReport


class ConflictDetectionAgent(BaseAgent[ConflictReport]):
    name = "Conflict Detection Agent"
    action = "detect_conflicts"
    prompt_name = "conflict_detection"
    schema = ConflictReport

    def _audit_label(self, output: ConflictReport) -> str:
        return f"{len(output.conflicts)} conflicts"

    def _audit_escalation(self, output: ConflictReport) -> bool:
        return output.requires_escalation
