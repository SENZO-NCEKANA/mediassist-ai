"""Tests for the LLM-backed agents using a fake LLM client (offline)."""

from __future__ import annotations

from typing import Any

from mediassist.agents.clinical_extraction import ClinicalExtractionAgent
from mediassist.agents.conflict_detection import ConflictDetectionAgent
from mediassist.agents.document_analysis import DocumentAnalysisAgent
from mediassist.agents.medication_reconciliation import (
    MedicationReconciliationAgent,
)
from mediassist.agents.planner import PlannerAgent
from mediassist.agents.safety_validation import SafetyValidationAgent
from mediassist.audit.logger import AuditLogger, quote_fingerprint
from mediassist.config import Settings
from mediassist.llm.client import LLMClient
from mediassist.models.clinical import ClinicalExtraction
from mediassist.models.conflict import Conflict, ConflictReport, Severity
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
from mediassist.models.document import DocumentType
from mediassist.models.safety import SafetyCategory, SafetyFlag, SafetyReport


# --- Fake LLM plumbing --------------------------------------------------------


class _Usage:
    input_tokens = 10
    output_tokens = 5


class _Response:
    def __init__(self, parsed: Any) -> None:
        self.parsed_output = parsed
        self.stop_reason = "end_turn"
        self._request_id = "req_test"
        self.usage = _Usage()
        self.model = "claude-opus-4-8"
        self.stop_details = None


class _FakeMessages:
    def __init__(self, parsed: Any) -> None:
        self._parsed = parsed

    def parse(self, **_kwargs: Any) -> _Response:
        return _Response(self._parsed)


class _FakeRaw:
    def __init__(self, parsed: Any) -> None:
        self.messages = _FakeMessages(parsed)


def _llm(parsed: Any) -> LLMClient:
    return LLMClient(
        _FakeRaw(parsed),
        settings=Settings(model="claude-opus-4-8", max_tokens=16000),
    )


# --- Clinical Extraction ------------------------------------------------------


def test_extraction_agent_returns_parsed_and_audits() -> None:
    extraction = ClinicalExtraction.empty()
    extraction.patient = PatientInfo(
        name=Field.verified("Jane Roe", source_document_id="d1",
                            quote="Patient: Jane Roe MRN 55-1"),
        age=Field.missing(),
        gender=Field.missing(),
        mrn=Field.missing(),
    )
    audit = AuditLogger()
    agent = ClinicalExtractionAgent(_llm(extraction), audit)

    out = agent.run("<documents>")

    assert out is extraction
    assert len(audit.trail) == 1
    event = audit.trail[0]
    assert event.agent == "Clinical Extraction Agent"
    assert event.evidence_refs  # at least one ref from the verified name
    # PHI must NOT appear in the audit trail; the fingerprint must.
    serialized = audit.to_jsonl()
    assert "Jane Roe" not in serialized
    assert quote_fingerprint("Patient: Jane Roe MRN 55-1") in serialized


# --- Medication Reconciliation ------------------------------------------------


def test_medication_agent_classification_and_support() -> None:
    recon = MedicationReconciliation(
        medications=[
            MedicationRecord(
                medication="aspirin",
                classification=MedicationClassification.CONTINUED,
                evidence=None,
            ),
            MedicationRecord(
                medication="warfarin",
                classification=MedicationClassification.REASON_UNCLEAR,
                evidence=None,
            ),
        ]
    )
    audit = AuditLogger()
    agent = MedicationReconciliationAgent(_llm(recon), audit)

    out = agent.run("<documents>")

    # A classification without verifiable evidence is unsupported.
    assert out.medications[0].is_supported is False
    assert out.medications[1].classification == (
        MedicationClassification.REASON_UNCLEAR
    )
    assert "2 medications" in audit.trail[0].result


# --- Conflict Detection -------------------------------------------------------


def test_conflict_agent_flags_escalation() -> None:
    report = ConflictReport(
        conflicts=[
            Conflict(
                conflict_detected=True,
                severity=Severity.HIGH,
                details="Admission note says pneumonia; discharge says CHF.",
                requires_escalation=True,
            )
        ]
    )
    audit = AuditLogger()
    agent = ConflictDetectionAgent(_llm(report), audit)

    agent.run("<context>")

    assert audit.trail[0].escalation is True
    assert audit.trail[0].result == "1 conflicts"


# --- Safety Validation --------------------------------------------------------


def test_safety_agent_flags_escalation() -> None:
    report = SafetyReport(
        flags=[
            SafetyFlag(
                category=SafetyCategory.PENDING_INVESTIGATION,
                detail="Blood culture results pending.",
                requires_escalation=True,
            )
        ]
    )
    audit = AuditLogger()
    agent = SafetyValidationAgent(_llm(report), audit)

    agent.run("<context>")

    assert audit.trail[0].escalation is True
    assert "1 safety flags" in audit.trail[0].result


# --- Planner & Document Analysis ----------------------------------------------


def test_planner_agent() -> None:
    plan = ExecutionPlan(
        documents_found=["d1", "d2"],
        priority_order=["d1", "d2"],
        required_tools=["lab_reference"],
        missing_information=["discharge medication list"],
    )
    audit = AuditLogger()
    out = PlannerAgent(_llm(plan), audit).run("<docs>")
    assert out.documents_found == ["d1", "d2"]
    assert "2 docs" in audit.trail[0].result


def test_document_analysis_agent() -> None:
    result = DocumentAnalysisResult(
        classifications=[
            DocumentClassification(
                document_id="d1", doc_type=DocumentType.ADMISSION_NOTE
            )
        ]
    )
    audit = AuditLogger()
    out = DocumentAnalysisAgent(_llm(result), audit).run("<docs>")
    assert out.classifications[0].doc_type == DocumentType.ADMISSION_NOTE
    assert "classified 1" in audit.trail[0].result
