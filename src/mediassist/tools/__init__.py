"""Clinical tools: drug interactions, lab reference, escalation.

Each data-backed tool sits behind a swappable source interface so the local JSON
dataset can later be replaced by a validated external source (RxNorm/SAHPRA/lab
catalogues) without changing the agents or orchestrator.
"""

from mediassist.tools.drug_interaction import (
    DrugInteractionSource,
    DrugInteractionTool,
    JsonDrugInteractionSource,
)
from mediassist.tools.escalation import evaluate_escalation
from mediassist.tools.lab_reference import (
    JsonLabReferenceSource,
    LabReferenceSource,
    LabReferenceTool,
)

__all__ = [
    "DrugInteractionTool",
    "DrugInteractionSource",
    "JsonDrugInteractionSource",
    "LabReferenceTool",
    "LabReferenceSource",
    "JsonLabReferenceSource",
    "evaluate_escalation",
]
