"""Pipeline state and inputs threaded through the orchestrator."""

from __future__ import annotations

from dataclasses import dataclass, field

from mediassist.models.clinical import ClinicalExtraction
from mediassist.models.conflict import ConflictReport
from mediassist.models.document import ExtractedDocument
from mediassist.models.medication import MedicationReconciliation
from mediassist.models.planning import DocumentAnalysisResult, ExecutionPlan
from mediassist.models.safety import SafetyReport
from mediassist.models.summary import DischargeSummaryDraft
from mediassist.models.tools import (
    DrugInteractionResult,
    EscalationDecision,
    LabInterpretation,
)


@dataclass
class SourceFile:
    """A raw input file (bytes) to be run through OCR before processing."""

    document_id: str
    data: bytes
    media_type: str = "application/pdf"


@dataclass
class PipelineState:
    """Mutable state accumulated as the pipeline runs."""

    documents: list[ExtractedDocument]
    iterations: int = 0
    plan: ExecutionPlan | None = None
    analysis: DocumentAnalysisResult | None = None
    extraction: ClinicalExtraction | None = None
    medications: MedicationReconciliation | None = None
    interactions: list[DrugInteractionResult] = field(default_factory=list)
    labs: list[LabInterpretation] = field(default_factory=list)
    conflicts: ConflictReport | None = None
    safety: SafetyReport | None = None
    escalation: EscalationDecision | None = None
    draft: DischargeSummaryDraft | None = None
