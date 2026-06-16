"""End-to-end orchestrator test with a schema-routed fake LLM (offline)."""

from __future__ import annotations

from typing import Any

from mediassist.audit.logger import AuditLogger, quote_fingerprint
from mediassist.config import Settings
from mediassist.llm.client import LLMClient
from mediassist.models.clinical import (
    ClinicalExtraction,
    Diagnoses,
    LabValue,
)
from mediassist.models.conflict import ConflictReport
from mediassist.models.document import (
    DocumentType,
    ExtractedDocument,
    OCRSource,
)
from mediassist.models.evidence import Field
from mediassist.models.medication import (
    MedicationClassification,
    MedicationReconciliation,
    MedicationRecord,
)
from mediassist.models.patient import PatientInfo
from mediassist.models.planning import (
    DocumentAnalysisResult,
    DocumentClassification,
    ExecutionPlan,
)
from mediassist.models.quality import QualityReport
from mediassist.models.safety import SafetyCategory, SafetyFlag, SafetyReport
from mediassist.orchestrator.pipeline import (
    ITERATION_LIMIT_MESSAGE,
    DischargePipeline,
)


# --- Schema-routed fake LLM ---------------------------------------------------


class _Usage:
    input_tokens = 10
    output_tokens = 5


class _Resp:
    def __init__(self, parsed: Any) -> None:
        self.parsed_output = parsed
        self.stop_reason = "end_turn"
        self._request_id = "req"
        self.usage = _Usage()
        self.model = "claude-opus-4-8"
        self.stop_details = None


class _Messages:
    def __init__(self, mapping: dict[type, Any]) -> None:
        self._mapping = mapping

    def parse(self, **kwargs: Any) -> _Resp:
        schema = kwargs["output_format"]
        assert schema in self._mapping, f"no canned response for {schema}"
        return _Resp(self._mapping[schema])


class _Raw:
    def __init__(self, mapping: dict[type, Any]) -> None:
        self.messages = _Messages(mapping)


PHI_QUOTE = "Patient: Jane Roe, MRN 0099887"


def _canned_responses() -> dict[type, Any]:
    extraction = ClinicalExtraction.empty()
    extraction.patient = PatientInfo(
        name=Field.verified("Jane Roe", source_document_id="adm", quote=PHI_QUOTE),
        age=Field.missing(),
        gender=Field.missing(),
        mrn=Field.missing(),
    )
    extraction.diagnoses = Diagnoses(
        primary=Field.verified(
            "Community-acquired pneumonia",
            source_document_id="adm",
            quote="Dx: community-acquired pneumonia",
        ),
        secondary=[],
    )
    extraction.labs = [
        LabValue(
            name=Field.verified("creatinine", source_document_id="adm",
                                quote="Creatinine 450"),
            value=Field.verified("450", source_document_id="adm",
                                 quote="Creatinine 450"),
            unit=Field.verified("umol/L", source_document_id="adm",
                                quote="450 umol/L"),
        )
    ]

    meds = MedicationReconciliation(
        medications=[
            MedicationRecord(
                medication="warfarin",
                classification=MedicationClassification.CONTINUED,
            ),
            MedicationRecord(
                medication="aspirin",
                classification=MedicationClassification.CONTINUED,
            ),
        ]
    )

    return {
        ExecutionPlan: ExecutionPlan(
            documents_found=["adm"],
            priority_order=["adm"],
            required_tools=["lab_reference", "drug_interaction"],
            missing_information=["discharge date"],
        ),
        DocumentAnalysisResult: DocumentAnalysisResult(
            classifications=[
                DocumentClassification(
                    document_id="adm", doc_type=DocumentType.ADMISSION_NOTE
                )
            ]
        ),
        ClinicalExtraction: extraction,
        MedicationReconciliation: meds,
        ConflictReport: ConflictReport(conflicts=[]),
        SafetyReport: SafetyReport(
            flags=[
                SafetyFlag(
                    category=SafetyCategory.PENDING_INVESTIGATION,
                    detail="Blood culture results pending.",
                    requires_escalation=True,
                )
            ]
        ),
    }


def _document() -> ExtractedDocument:
    return ExtractedDocument(
        document_id="adm",
        text="Admission note. Dx pneumonia. Creatinine 450. Warfarin, aspirin.",
        source=OCRSource.PDFPLUMBER,
        page_count=1,
        quality=QualityReport(
            pages=1, total_chars=60, chars_per_page=60.0, alpha_ratio=0.8,
            empty_pages=0, acceptable=True, reasons=[],
        ),
    )


def _pipeline(max_iterations: int = 20) -> DischargePipeline:
    llm = LLMClient(
        _Raw(_canned_responses()),
        settings=Settings(model="claude-opus-4-8", max_tokens=16000),
    )
    return DischargePipeline(
        llm=llm,
        audit=AuditLogger(),
        ocr=None,
        settings=Settings(max_iterations=max_iterations),
    )


# --- Tests --------------------------------------------------------------------


def test_pipeline_produces_draft() -> None:
    result = _pipeline().run_from_documents([_document()])

    assert result.halted is False
    md = result.draft.markdown
    assert md.startswith("# DISCHARGE SUMMARY DRAFT")
    assert "## Clinician Review Required" in md
    assert "Community-acquired pneumonia" in md
    # Discharge date was never provided -> MISSING marker present.
    assert "[MISSING - CLINICIAN REVIEW REQUIRED]" in md


def test_pipeline_escalates_on_interaction_and_critical_lab() -> None:
    result = _pipeline().run_from_documents([_document()])

    assert result.escalation is not None
    assert result.escalation.escalation_required is True
    reason = result.escalation.reason
    assert "Severe drug interaction" in reason  # warfarin + aspirin
    assert "Critical lab value" in reason       # creatinine 450


def test_pipeline_audit_trail_is_complete_and_phi_free() -> None:
    pipe = _pipeline()
    pipe.run_from_documents([_document()])

    agents = {e.agent for e in pipe.audit.trail}
    # All agents + tools recorded.
    for expected in [
        "Planner Agent",
        "Document Analysis Agent",
        "Clinical Extraction Agent",
        "Lab Reference Tool",
        "Medication Reconciliation Agent",
        "Drug Interaction Tool",
        "Conflict Detection Agent",
        "Safety Validation Agent",
        "Escalation Tool",
        "Discharge Summary Generator",
    ]:
        assert expected in agents

    serialized = pipe.audit.to_jsonl()
    # PHI never leaks into the audit trail; the fingerprint does.
    assert "Jane Roe" not in serialized
    assert "0099887" not in serialized
    assert quote_fingerprint(PHI_QUOTE) in serialized


def test_pipeline_halts_at_iteration_limit() -> None:
    result = _pipeline(max_iterations=3).run_from_documents([_document()])

    assert result.halted is True
    assert result.message == ITERATION_LIMIT_MESSAGE
    assert result.draft is None
