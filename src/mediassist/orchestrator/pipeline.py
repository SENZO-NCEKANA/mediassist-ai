"""The discharge-summary orchestrator.

Runs the spec's fixed sequence, threading a :class:`PipelineState`:

    Planner → Document Analysis → Clinical Extraction
            → Lab Reference tool → Medication Reconciliation
            → Drug Interaction tool → Conflict Detection
            → Safety Validation → Escalation tool → Summary Generator

Every agent and tool step increments an iteration counter; exceeding
``MAX_ITERATIONS`` (default 20) halts execution and returns the spec's manual-
review message. The orchestrator owns context construction for each agent and
aggregates escalation triggers from the tools, conflicts, and safety report.
"""

from __future__ import annotations

from dataclasses import dataclass

from mediassist.agents.clinical_extraction import ClinicalExtractionAgent
from mediassist.agents.conflict_detection import ConflictDetectionAgent
from mediassist.agents.document_analysis import DocumentAnalysisAgent
from mediassist.agents.medication_reconciliation import (
    MedicationReconciliationAgent,
)
from mediassist.agents.planner import PlannerAgent
from mediassist.agents.safety_validation import SafetyValidationAgent
from mediassist.agents.summary_generator import SummaryGenerator
from mediassist.audit.logger import AuditEvent, AuditLogger
from mediassist.config import Settings, get_settings
from mediassist.llm.client import LLMClient
from mediassist.models.clinical import ClinicalExtraction
from mediassist.models.document import ExtractedDocument
from mediassist.models.summary import DischargeSummaryDraft
from mediassist.models.tools import EscalationDecision
from mediassist.orchestrator.state import PipelineState, SourceFile
from mediassist.tools.drug_interaction import DrugInteractionTool
from mediassist.tools.escalation import evaluate_escalation
from mediassist.tools.lab_reference import LabReferenceTool

ITERATION_LIMIT_MESSAGE = "Iteration limit reached. Manual review required."


class IterationLimitExceeded(RuntimeError):
    """Raised internally when the orchestrator exceeds MAX_ITERATIONS."""


@dataclass
class PipelineResult:
    """The outcome of a pipeline run."""

    halted: bool
    message: str | None
    draft: DischargeSummaryDraft | None
    escalation: EscalationDecision | None
    state: PipelineState
    audit_trail: tuple[AuditEvent, ...]


class DischargePipeline:
    """Deterministic sequential orchestrator over the agents and tools."""

    def __init__(
        self,
        *,
        llm: LLMClient,
        audit: AuditLogger | None = None,
        ocr=None,
        settings: Settings | None = None,
        drug_tool: DrugInteractionTool | None = None,
        lab_tool: LabReferenceTool | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.audit = audit or AuditLogger()
        self.ocr = ocr
        self.planner = PlannerAgent(llm, self.audit)
        self.doc_analysis = DocumentAnalysisAgent(llm, self.audit)
        self.extraction_agent = ClinicalExtractionAgent(llm, self.audit)
        self.med_agent = MedicationReconciliationAgent(llm, self.audit)
        self.conflict_agent = ConflictDetectionAgent(llm, self.audit)
        self.safety_agent = SafetyValidationAgent(llm, self.audit)
        self.summary = SummaryGenerator()
        self.drug_tool = drug_tool or DrugInteractionTool()
        self.lab_tool = lab_tool or LabReferenceTool()

    @classmethod
    def default(cls) -> DischargePipeline:
        from mediassist.ocr.pipeline import OCRPipeline

        return cls(llm=LLMClient.default(), ocr=OCRPipeline.default())

    # --- Entry points ---------------------------------------------------------

    def run_from_files(self, files: list[SourceFile]) -> PipelineResult:
        """OCR each raw file, then run the pipeline."""
        if self.ocr is None:
            raise ValueError("No OCR pipeline configured; use run_from_documents.")
        documents = [
            self.ocr.process(
                document_id=f.document_id, data=f.data, media_type=f.media_type
            )
            for f in files
        ]
        return self.run_from_documents(documents)

    def run_from_documents(
        self, documents: list[ExtractedDocument]
    ) -> PipelineResult:
        """Run the pipeline over already-extracted documents."""
        state = PipelineState(documents=list(documents))
        try:
            self._run(state)
            return PipelineResult(
                halted=False,
                message=None,
                draft=state.draft,
                escalation=state.escalation,
                state=state,
                audit_trail=self.audit.trail,
            )
        except IterationLimitExceeded:
            return PipelineResult(
                halted=True,
                message=ITERATION_LIMIT_MESSAGE,
                draft=None,
                escalation=state.escalation,
                state=state,
                audit_trail=self.audit.trail,
            )

    # --- The sequence ---------------------------------------------------------

    def _run(self, state: PipelineState) -> None:
        # 1. Planner
        self._step(state)
        state.plan = self.planner.run(self._planner_context(state))

        # 2. Document Analysis (classify, then apply to documents)
        self._step(state)
        state.analysis = self.doc_analysis.run(self._documents_blob(state))
        self._apply_classifications(state)

        # 3. Clinical Extraction
        self._step(state)
        state.extraction = self.extraction_agent.run(self._documents_blob(state))

        # 4. Lab Reference tool
        self._step(state)
        self._interpret_labs(state)

        # 5. Medication Reconciliation
        self._step(state)
        state.medications = self.med_agent.run(self._documents_blob(state))

        # 6. Drug Interaction tool
        self._step(state)
        self._check_interactions(state)

        # 7. Conflict Detection
        self._step(state)
        state.conflicts = self.conflict_agent.run(self._conflict_context(state))

        # 8. Safety Validation
        self._step(state)
        state.safety = self.safety_agent.run(self._safety_context(state))

        # 9. Escalation tool
        self._step(state)
        self._aggregate_escalation(state)

        # 10. Summary Generator (deterministic render)
        self._step(state)
        state.draft = self.summary.render(
            extraction=state.extraction,
            medications=state.medications,
            conflicts=state.conflicts,
            safety=state.safety,
            escalations=state.escalation.reasons if state.escalation else [],
        )
        self.audit.record(
            agent=self.summary.name,
            action="render_draft",
            result=f"has_missing={state.draft.has_missing}",
            escalation=state.draft.escalation_required,
        )

    # --- Iteration guard ------------------------------------------------------

    def _step(self, state: PipelineState) -> None:
        state.iterations += 1
        if state.iterations > self.settings.max_iterations:
            raise IterationLimitExceeded()

    # --- Tool steps -----------------------------------------------------------

    def _interpret_labs(self, state: PipelineState) -> None:
        extraction = state.extraction or ClinicalExtraction.empty()
        items: list[tuple[str, str | None, str | None]] = []
        for lab in extraction.labs:
            if lab.name.is_verified and lab.value.is_verified:
                unit = lab.unit.value if lab.unit.is_verified else None
                items.append((lab.name.value, lab.value.value, unit))
        state.labs = self.lab_tool.interpret_many(items)
        critical = sum(1 for x in state.labs if x.is_critical)
        self.audit.record(
            agent=self.lab_tool.name,
            action="interpret_labs",
            tool="lab_reference",
            result=f"{len(state.labs)} labs, {critical} critical",
            escalation=critical > 0,
        )

    def _check_interactions(self, state: PipelineState) -> None:
        meds = state.medications.medications if state.medications else []
        names = [m.medication for m in meds]
        state.interactions = self.drug_tool.check_pairs(names)
        severe = sum(1 for x in state.interactions if x.is_severe)
        self.audit.record(
            agent=self.drug_tool.name,
            action="check_interactions",
            tool="drug_interaction",
            result=f"{len(state.interactions)} interactions, {severe} severe",
            escalation=severe > 0,
        )

    def _aggregate_escalation(self, state: PipelineState) -> None:
        extra: list[str] = []
        if state.medications is not None and not state.medications.medications:
            extra.append("No medication history found in source documents.")
        decision = evaluate_escalation(
            interactions=state.interactions,
            labs=state.labs,
            conflicts=state.conflicts,
            safety=state.safety,
            extra_reasons=extra,
        )
        state.escalation = decision
        self.audit.record(
            agent="Escalation Tool",
            action="evaluate_escalation",
            tool="escalation",
            result=(
                f"required={decision.escalation_required} "
                f"({len(decision.reasons)} reasons)"
            ),
            escalation=decision.escalation_required,
        )

    # --- Context builders -----------------------------------------------------

    def _apply_classifications(self, state: PipelineState) -> None:
        if state.analysis is None:
            return
        by_id = {c.document_id: c.doc_type for c in state.analysis.classifications}
        for doc in state.documents:
            if doc.document_id in by_id:
                doc.doc_type = by_id[doc.document_id]

    def _documents_blob(self, state: PipelineState) -> str:
        parts = []
        for d in state.documents:
            header = f"=== DOCUMENT id={d.document_id} type={d.doc_type.value} ==="
            parts.append(f"{header}\n{d.text}")
        return "\n\n".join(parts) if parts else "(no documents)"

    def _planner_context(self, state: PipelineState) -> str:
        lines = ["Available documents:"]
        for d in state.documents:
            preview = d.text[:200].replace("\n", " ")
            lines.append(
                f"- id={d.document_id} type={d.doc_type.value} "
                f"source={d.source.value} preview={preview!r}"
            )
        return "\n".join(lines)

    def _conflict_context(self, state: PipelineState) -> str:
        extraction = state.extraction.model_dump_json() if state.extraction else "{}"
        meds = state.medications.model_dump_json() if state.medications else "{}"
        return (
            f"{self._documents_blob(state)}\n\n"
            f"EXTRACTION:\n{extraction}\n\n"
            f"MEDICATIONS:\n{meds}"
        )

    def _safety_context(self, state: PipelineState) -> str:
        extraction = state.extraction.model_dump_json() if state.extraction else "{}"
        meds = state.medications.model_dump_json() if state.medications else "{}"
        conflicts = state.conflicts.model_dump_json() if state.conflicts else "{}"
        return (
            f"EXTRACTION:\n{extraction}\n\n"
            f"MEDICATIONS:\n{meds}\n\n"
            f"CONFLICTS:\n{conflicts}"
        )
