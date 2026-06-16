"""Tests for the deterministic Summary Generator (no LLM).

These prove the render-layer anti-fabrication guarantee: unbacked values become
the MISSING marker, the draft is always stamped, and a Clinician Review section
is always present.
"""

from __future__ import annotations

from mediassist import MISSING_MARKER
from mediassist.agents.summary_generator import SummaryGenerator
from mediassist.models.clinical import (
    ClinicalExtraction,
    Diagnoses,
    FollowUpPlan,
)
from mediassist.models.conflict import Conflict, ConflictReport, Severity
from mediassist.models.evidence import Field
from mediassist.models.medication import (
    MedicationClassification,
    MedicationReconciliation,
    MedicationRecord,
)
from mediassist.models.patient import PatientInfo
from mediassist.models.safety import (
    SafetyCategory,
    SafetyFlag,
    SafetyReport,
)


def _empty_inputs():
    return dict(
        extraction=ClinicalExtraction.empty(),
        medications=MedicationReconciliation(),
        conflicts=ConflictReport(),
        safety=SafetyReport(),
    )


def test_all_missing_draft_is_stamped_and_marks_missing() -> None:
    draft = SummaryGenerator().render(**_empty_inputs())
    md = draft.markdown

    # Always stamped as a draft.
    assert md.startswith("# DISCHARGE SUMMARY DRAFT")
    assert "NOT a final medical document" in md
    # Every unbacked value is the MISSING marker.
    assert MISSING_MARKER in md
    assert draft.has_missing is True
    # Clinician review section always present.
    assert "## Clinician Review Required" in md
    # All spec sections present.
    for section in [
        "## Patient Information",
        "## Admission Summary",
        "## Hospital Course",
        "## Procedures",
        "## Medication Changes",
        "## Follow-Up Plan",
        "## Pending Results",
        "## Safety Flags",
    ]:
        assert section in md


def test_verified_values_render_and_are_not_marked_missing() -> None:
    extraction = ClinicalExtraction.empty()
    extraction.patient = PatientInfo(
        name=Field.verified("Jane Roe", source_document_id="d1",
                            quote="Patient: Jane Roe"),
        age=Field.verified("64", source_document_id="d1", quote="Age 64"),
        gender=Field.missing(),
        mrn=Field.missing(),
    )
    extraction.diagnoses = Diagnoses(
        primary=Field.verified("Community-acquired pneumonia",
                               source_document_id="d1",
                               quote="Dx: community-acquired pneumonia"),
        secondary=[],
    )
    draft = SummaryGenerator().render(
        extraction=extraction,
        medications=MedicationReconciliation(),
        conflicts=ConflictReport(),
        safety=SafetyReport(),
    )
    md = draft.markdown
    assert "Jane Roe" in md
    assert "Community-acquired pneumonia" in md
    # gender/mrn are still missing
    assert MISSING_MARKER in md


def test_unsupported_medication_is_flagged_for_review() -> None:
    meds = MedicationReconciliation(
        medications=[
            MedicationRecord(
                medication="warfarin",
                classification=MedicationClassification.REASON_UNCLEAR,
                evidence=None,
            )
        ]
    )
    draft = SummaryGenerator().render(
        extraction=ClinicalExtraction.empty(),
        medications=meds,
        conflicts=ConflictReport(),
        safety=SafetyReport(),
    )
    md = draft.markdown
    assert "warfarin" in md
    assert "evidence unclear" in md
    assert "Medication 'warfarin' change is unverified" in md


def test_escalation_surfaces_in_flags_and_review() -> None:
    conflicts = ConflictReport(
        conflicts=[
            Conflict(
                conflict_detected=True,
                severity=Severity.HIGH,
                details="Two different discharge dates recorded.",
                requires_escalation=True,
            )
        ]
    )
    safety = SafetyReport(
        flags=[
            SafetyFlag(
                category=SafetyCategory.PENDING_INVESTIGATION,
                detail="Troponin result pending.",
                requires_escalation=True,
            )
        ]
    )
    draft = SummaryGenerator().render(
        extraction=ClinicalExtraction.empty(),
        medications=MedicationReconciliation(),
        conflicts=conflicts,
        safety=safety,
        escalations=["Severe drug interaction detected."],
    )
    md = draft.markdown
    assert draft.escalation_required is True
    assert "[ESCALATE]" in md
    # Pending result shows in its own section.
    assert "Troponin result pending." in md
    # External escalation reason shows in the review section.
    assert "Severe drug interaction detected." in md


def test_follow_up_present_renders_values() -> None:
    extraction = ClinicalExtraction.empty()
    extraction.follow_up = FollowUpPlan(
        clinic_visits=[
            Field.verified("Cardiology clinic in 2 weeks",
                           source_document_id="d1",
                           quote="F/U cardiology 2/52")
        ],
        specialist_referrals=[],
    )
    draft = SummaryGenerator().render(
        extraction=extraction,
        medications=MedicationReconciliation(),
        conflicts=ConflictReport(),
        safety=SafetyReport(),
    )
    assert "Cardiology clinic in 2 weeks" in draft.markdown
