"""Summary Generator — a deterministic renderer (NOT an LLM call).

This is the final safety gate. It assembles the spec's fixed template purely
from already-verified structured data, calling ``Field.render()`` so any value
not backed by source evidence becomes ``[MISSING - CLINICIAN REVIEW REQUIRED]``.
Because no model generates this text, the draft cannot contain fabricated
content — it can only reflect what upstream agents verified.

The draft is always stamped as a DRAFT and always carries a
"Clinician Review Required" section.
"""

from __future__ import annotations

from mediassist import MISSING_MARKER
from mediassist.models.clinical import ClinicalExtraction
from mediassist.models.conflict import ConflictReport, Severity
from mediassist.models.evidence import Field, render_field
from mediassist.models.medication import MedicationReconciliation
from mediassist.models.safety import SafetyReport
from mediassist.models.summary import DischargeSummaryDraft

_DRAFT_BANNER = (
    "> ⚠️ **DRAFT — NOT a final medical document.** All content must be "
    "reviewed and approved by a clinician before any clinical use."
)

_REVIEW_STATEMENT = (
    "This document is a draft generated to reduce administrative burden. "
    "A clinician must review every section, resolve all flagged items, and "
    "approve the summary before it is used. The AI has not signed, finalised, "
    "or approved anything."
)


def _field_line(label: str, field: Field) -> str:
    return f"- **{label}:** {render_field(field)}"


def _render_field_list(items: list[Field]) -> list[str]:
    """Bullet the verified items; emit the MISSING marker if none are verified."""
    verified = [i for i in items if i.is_verified]
    if not verified:
        return [f"- {MISSING_MARKER}"]
    return [f"- {i.render()}" for i in verified]


class SummaryGenerator:
    """Renders a :class:`DischargeSummaryDraft` from structured pipeline output."""

    name = "Discharge Summary Generator"

    def render(
        self,
        *,
        extraction: ClinicalExtraction,
        medications: MedicationReconciliation,
        conflicts: ConflictReport,
        safety: SafetyReport,
        escalations: list[str] | None = None,
    ) -> DischargeSummaryDraft:
        escalations = escalations or []
        lines: list[str] = ["# DISCHARGE SUMMARY DRAFT", "", _DRAFT_BANNER, ""]

        # Patient Information
        p = extraction.patient
        lines += [
            "## Patient Information",
            _field_line("Name", p.name),
            _field_line("Age", p.age),
            _field_line("Gender", p.gender),
            _field_line("MRN", p.mrn),
            "",
        ]

        # Admission Summary
        a = extraction.admission
        lines += [
            "## Admission Summary",
            _field_line("Admission Date", a.admission_date),
            _field_line("Discharge Date", a.discharge_date),
            _field_line("Ward", a.ward),
            _field_line("Attending Physician", a.attending_physician),
            "",
        ]

        # Hospital Course (diagnoses)
        d = extraction.diagnoses
        lines += [
            "## Hospital Course",
            f"**Primary Diagnosis:** {render_field(d.primary)}",
            "",
            "**Secondary Diagnoses:**",
            *_render_field_list(d.secondary),
            "",
        ]

        # Procedures
        proc = extraction.procedures
        lines += [
            "## Procedures",
            "**Surgeries:**",
            *_render_field_list(proc.surgeries),
            "",
            "**Interventions:**",
            *_render_field_list(proc.interventions),
            "",
        ]

        # Medication Changes
        lines += ["## Medication Changes", *self._render_meds(medications), ""]

        # Follow-Up Plan
        f = extraction.follow_up
        lines += [
            "## Follow-Up Plan",
            "**Clinic Visits:**",
            *_render_field_list(f.clinic_visits),
            "",
            "**Specialist Referrals:**",
            *_render_field_list(f.specialist_referrals),
            "",
        ]

        # Pending Results
        lines += ["## Pending Results", *self._render_pending(safety), ""]

        # Safety Flags
        lines += ["## Safety Flags", *self._render_safety(safety, conflicts), ""]

        # Clinician Review Required (always present)
        lines += [
            "## Clinician Review Required",
            _REVIEW_STATEMENT,
            "",
            *self._render_review_items(extraction, medications, conflicts,
                                       safety, escalations),
        ]

        markdown = "\n".join(lines).rstrip() + "\n"
        escalation_required = (
            conflicts.requires_escalation
            or safety.requires_escalation
            or bool(escalations)
        )
        return DischargeSummaryDraft(
            markdown=markdown,
            has_missing=MISSING_MARKER in markdown,
            escalation_required=escalation_required,
        )

    # --- section helpers ------------------------------------------------------

    def _render_meds(self, meds: MedicationReconciliation) -> list[str]:
        if not meds.medications:
            return [f"- {MISSING_MARKER}"]
        out: list[str] = []
        for m in meds.medications:
            suffix = "" if m.is_supported else "  _(evidence unclear — review)_"
            out.append(f"- **{m.medication}** — {m.classification.value}{suffix}")
        return out

    def _render_pending(self, safety: SafetyReport) -> list[str]:
        pending = safety.pending_investigations()
        if not pending:
            return [f"- {MISSING_MARKER}"]
        return [f"- {flag.detail}" for flag in pending]

    def _render_safety(
        self, safety: SafetyReport, conflicts: ConflictReport
    ) -> list[str]:
        out: list[str] = []
        for flag in safety.flags:
            mark = " **[ESCALATE]**" if flag.requires_escalation else ""
            out.append(f"- [{flag.category.value}] {flag.detail}{mark}")
        for c in conflicts.conflicts:
            mark = " **[ESCALATE]**" if c.requires_escalation else ""
            out.append(f"- [CONFLICT/{c.severity.value}] {c.details}{mark}")
        if not out:
            return ["- No safety flags or conflicts identified."]
        return out

    def _render_review_items(
        self,
        extraction: ClinicalExtraction,
        meds: MedicationReconciliation,
        conflicts: ConflictReport,
        safety: SafetyReport,
        escalations: list[str],
    ) -> list[str]:
        items: list[str] = []
        if not extraction.diagnoses.primary.is_verified:
            items.append("Primary diagnosis not found in source records.")
        if not extraction.admission.discharge_date.is_verified:
            items.append("Discharge date not found in source records.")
        for m in meds.medications:
            if not m.is_supported:
                items.append(
                    f"Medication '{m.medication}' change is unverified — confirm."
                )
        for flag in safety.flags:
            if flag.requires_escalation:
                items.append(f"[ESCALATION] {flag.detail}")
        for c in conflicts.conflicts:
            if c.requires_escalation or c.severity == Severity.HIGH:
                items.append(f"[ESCALATION] Conflict: {c.details}")
        for reason in escalations:
            items.append(f"[ESCALATION] {reason}")

        if not items:
            return ["- Review all sections and approve before clinical use."]
        return [f"- {item}" for item in items]
