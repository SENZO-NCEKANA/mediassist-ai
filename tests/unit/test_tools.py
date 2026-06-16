"""Tests for the clinical tools (drug interaction, lab reference, escalation)."""

from __future__ import annotations

from mediassist.models.conflict import Conflict, ConflictReport, Severity
from mediassist.models.safety import SafetyCategory, SafetyFlag, SafetyReport
from mediassist.models.tools import InteractionSeverity, LabFlag
from mediassist.tools.drug_interaction import DrugInteractionTool
from mediassist.tools.escalation import evaluate_escalation
from mediassist.tools.lab_reference import LabReferenceTool


# --- Drug interaction ---------------------------------------------------------


def test_known_severe_interaction() -> None:
    tool = DrugInteractionTool()
    res = tool.check("warfarin", "aspirin")
    assert res.interaction_found is True
    assert res.severity == InteractionSeverity.SEVERE
    assert res.is_severe is True


def test_interaction_is_order_independent() -> None:
    tool = DrugInteractionTool()
    a = tool.check("warfarin", "aspirin")
    b = tool.check("aspirin", "warfarin")
    assert a.interaction_found == b.interaction_found == True  # noqa: E712


def test_interaction_alias_resolution() -> None:
    tool = DrugInteractionTool()
    # coumadin -> warfarin, ASA -> aspirin
    res = tool.check("Coumadin", "ASA")
    assert res.interaction_found is True
    assert res.is_severe is True


def test_unknown_pair_is_not_asserted_safe() -> None:
    tool = DrugInteractionTool()
    res = tool.check("paracetamol", "vitamin c")
    assert res.interaction_found is False
    assert res.severity == InteractionSeverity.NONE
    assert "NOT a guarantee of safety" in res.recommendation


def test_check_pairs_returns_only_found() -> None:
    tool = DrugInteractionTool()
    meds = ["warfarin", "aspirin", "paracetamol"]
    results = tool.check_pairs(meds)
    pairs = {frozenset((r.drug_a.lower(), r.drug_b.lower())) for r in results}
    assert frozenset(("warfarin", "aspirin")) in pairs
    # paracetamol pairs have no known interaction, so they are excluded
    assert all(r.interaction_found for r in results)


def test_contraindicated_is_severe() -> None:
    tool = DrugInteractionTool()
    res = tool.check("methotrexate", "bactrim")  # alias -> trimethoprim-sulfa
    assert res.severity == InteractionSeverity.CONTRAINDICATED
    assert res.is_severe is True


# --- Lab reference ------------------------------------------------------------


def test_lab_critical_high() -> None:
    tool = LabReferenceTool()
    r = tool.interpret("creatinine", 450)
    assert r.flag == LabFlag.CRITICAL_HIGH
    assert r.is_critical is True
    assert "CRITICALLY high" in r.description


def test_lab_high_not_critical() -> None:
    tool = LabReferenceTool()
    r = tool.interpret("creatinine", 150)
    assert r.flag == LabFlag.HIGH
    assert "elevated above reference range" in r.description


def test_lab_normal() -> None:
    tool = LabReferenceTool()
    r = tool.interpret("potassium", 4.0)
    assert r.flag == LabFlag.NORMAL
    assert "within reference range" in r.description


def test_lab_alias_and_critical_low() -> None:
    tool = LabReferenceTool()
    r = tool.interpret("K", 2.1)  # alias -> potassium
    assert r.flag == LabFlag.CRITICAL_LOW
    assert r.is_critical is True


def test_lab_unknown_test_defers_to_clinician() -> None:
    tool = LabReferenceTool()
    r = tool.interpret("troponin", 0.5)
    assert r.flag == LabFlag.UNKNOWN
    assert "clinician interpretation required" in r.description


def test_lab_unparseable_value() -> None:
    tool = LabReferenceTool()
    r = tool.interpret("creatinine", "pending")
    assert r.flag == LabFlag.UNKNOWN


def test_lab_parses_value_with_unit_text() -> None:
    tool = LabReferenceTool()
    r = tool.interpret("sodium", "150 mmol/L")
    assert r.value == 150.0
    assert r.flag == LabFlag.HIGH


def test_lab_never_diagnoses() -> None:
    tool = LabReferenceTool()
    r = tool.interpret("creatinine", 450)
    lowered = r.description.lower()
    for forbidden in ("failure", "disease", "kidney", "diagnosis", "sepsis"):
        assert forbidden not in lowered


# --- Escalation ---------------------------------------------------------------


def test_escalation_on_severe_interaction() -> None:
    tool = DrugInteractionTool()
    decision = evaluate_escalation(
        interactions=[tool.check("warfarin", "aspirin")]
    )
    assert decision.escalation_required is True
    assert "Severe drug interaction" in decision.reason


def test_escalation_on_critical_lab() -> None:
    lab = LabReferenceTool().interpret("creatinine", 450)
    decision = evaluate_escalation(labs=[lab])
    assert decision.escalation_required is True
    assert "Critical lab value" in decision.reason


def test_escalation_on_high_conflict() -> None:
    conflicts = ConflictReport(
        conflicts=[
            Conflict(
                conflict_detected=True,
                severity=Severity.HIGH,
                details="Discharge date mismatch.",
                requires_escalation=False,
            )
        ]
    )
    decision = evaluate_escalation(conflicts=conflicts)
    assert decision.escalation_required is True


def test_escalation_on_pending_results() -> None:
    safety = SafetyReport(
        flags=[
            SafetyFlag(
                category=SafetyCategory.PENDING_INVESTIGATION,
                detail="Cultures pending.",
            )
        ]
    )
    decision = evaluate_escalation(safety=safety)
    assert decision.escalation_required is True


def test_no_escalation_when_clear() -> None:
    decision = evaluate_escalation(
        interactions=[],
        labs=[LabReferenceTool().interpret("potassium", 4.0)],
        conflicts=ConflictReport(),
        safety=SafetyReport(),
    )
    assert decision.escalation_required is False
    assert decision.reasons == []


def test_escalation_extra_reasons() -> None:
    decision = evaluate_escalation(extra_reasons=["Missing medication history."])
    assert decision.escalation_required is True
    assert "Missing medication history." in decision.reason
