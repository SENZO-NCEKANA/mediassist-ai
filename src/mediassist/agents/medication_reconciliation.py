"""Medication Reconciliation agent."""

from __future__ import annotations

from collections import Counter

from mediassist.agents.base import BaseAgent
from mediassist.models.medication import MedicationReconciliation


class MedicationReconciliationAgent(BaseAgent[MedicationReconciliation]):
    name = "Medication Reconciliation Agent"
    action = "reconcile_medications"
    prompt_name = "medication_reconciliation"
    schema = MedicationReconciliation

    def _audit_label(self, output: MedicationReconciliation) -> str:
        counts = Counter(m.classification.value for m in output.medications)
        if not counts:
            return "0 medications"
        breakdown = ", ".join(f"{n} {k}" for k, n in sorted(counts.items()))
        return f"{len(output.medications)} medications: {breakdown}"
