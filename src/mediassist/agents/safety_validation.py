"""Safety Validation agent."""

from __future__ import annotations

from mediassist.agents.base import BaseAgent
from mediassist.models.safety import SafetyReport


class SafetyValidationAgent(BaseAgent[SafetyReport]):
    name = "Safety Validation Agent"
    action = "validate_safety"
    prompt_name = "safety_validation"
    schema = SafetyReport

    def _audit_label(self, output: SafetyReport) -> str:
        return f"{len(output.flags)} safety flags"

    def _audit_escalation(self, output: SafetyReport) -> bool:
        return output.requires_escalation
