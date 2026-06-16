"""Escalation tool.

A pure aggregator of escalation triggers (spec):
- critical lab value detected
- severe drug interaction detected
- missing medication history
- diagnostic conflicts found
- pending results exist

Returns an :class:`EscalationDecision` listing every reason. It never suppresses
a trigger.
"""

from __future__ import annotations

from collections.abc import Sequence

from mediassist.models.conflict import ConflictReport, Severity
from mediassist.models.safety import SafetyReport
from mediassist.models.tools import (
    DrugInteractionResult,
    EscalationDecision,
    LabInterpretation,
)


def evaluate_escalation(
    *,
    interactions: Sequence[DrugInteractionResult] | None = None,
    labs: Sequence[LabInterpretation] | None = None,
    conflicts: ConflictReport | None = None,
    safety: SafetyReport | None = None,
    extra_reasons: Sequence[str] | None = None,
) -> EscalationDecision:
    """Aggregate all escalation triggers into a single decision."""
    reasons: list[str] = []

    for inter in interactions or []:
        if inter.is_severe:
            reasons.append(
                f"Severe drug interaction: {inter.drug_a} + {inter.drug_b} "
                f"({inter.severity.value})."
            )

    for lab in labs or []:
        if lab.is_critical:
            unit = f" {lab.unit}" if lab.unit else ""
            reasons.append(
                f"Critical lab value: {lab.name} = {lab.value}{unit}."
            )

    if conflicts is not None:
        for c in conflicts.conflicts:
            if c.requires_escalation or c.severity == Severity.HIGH:
                reasons.append(f"Diagnostic/record conflict: {c.details}")

    if safety is not None:
        for flag in safety.flags:
            if flag.requires_escalation:
                reasons.append(f"Safety flag: {flag.detail}")
        if safety.pending_investigations():
            reasons.append("Pending investigations/results are outstanding.")

    for reason in extra_reasons or []:
        reasons.append(reason)

    return EscalationDecision(escalation_required=bool(reasons), reasons=reasons)
