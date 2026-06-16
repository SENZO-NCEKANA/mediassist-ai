"""Tests for the PHI-safe audit logger."""

from __future__ import annotations

from mediassist.audit.logger import (
    AuditLogger,
    EvidenceRef,
    quote_fingerprint,
)
from mediassist.llm.client import TokenUsage
from mediassist.models.evidence import Field


def test_record_appends_in_order() -> None:
    log = AuditLogger()
    log.record(agent="Planner", action="plan")
    log.record(agent="Medication Agent", action="reconcile", result="DOSE_CHANGED")

    trail = log.trail
    assert [e.agent for e in trail] == ["Planner", "Medication Agent"]
    assert trail[1].result == "DOSE_CHANGED"
    assert trail[0].timestamp <= trail[1].timestamp


def test_record_captures_token_usage_and_metadata() -> None:
    log = AuditLogger()
    log.record(
        agent="Clinical Extraction",
        action="extract",
        model="claude-opus-4-8",
        request_id="req_9",
        usage=TokenUsage(input_tokens=100, output_tokens=20),
        escalation=False,
    )
    e = log.trail[0]
    assert e.model == "claude-opus-4-8"
    assert e.request_id == "req_9"
    assert e.input_tokens == 100
    assert e.output_tokens == 20


def test_evidence_ref_from_verified_field_has_fingerprint_not_quote() -> None:
    f = Field.verified(
        "2026-06-14",
        source_document_id="doc-1",
        quote="Discharge Date: 2026-06-14 for John Doe MRN 0099887",
        confidence=0.9,
    )
    ref = EvidenceRef.from_field(f)
    assert ref is not None
    assert ref.source_document_id == "doc-1"
    assert ref.confidence == 0.9
    # The fingerprint is present...
    assert ref.quote_fingerprint == quote_fingerprint(f.evidence.quote)
    # ...and is NOT the raw quote.
    assert "John Doe" not in (ref.quote_fingerprint or "")
    assert "2026-06-14" not in (ref.quote_fingerprint or "")


def test_evidence_ref_none_for_unverified_field() -> None:
    assert EvidenceRef.from_field(Field.missing()) is None


def test_fingerprint_is_deterministic_and_irreversible() -> None:
    q = "Patient: Jane Roe, MRN 12345"
    fp = quote_fingerprint(q)
    assert fp == quote_fingerprint(q)  # deterministic
    assert q not in fp
    assert "Jane Roe" not in fp
    assert len(fp) == 16


def test_serialized_trail_contains_no_phi() -> None:
    """The crucial PHI-safety guarantee: raw quote text never reaches the log."""
    log = AuditLogger()
    phi_quote = "Patient John Doe, MRN 0099887, Discharge Date 2026-06-14"
    field = Field.verified(
        "2026-06-14", source_document_id="doc-1", quote=phi_quote
    )
    log.record(
        agent="Clinical Extraction",
        action="extract_discharge_date",
        result="FOUND",
        evidence_refs=[EvidenceRef.from_field(field)],  # type: ignore[list-item]
        confidence=0.9,
    )

    serialized = log.to_jsonl()
    assert "John Doe" not in serialized
    assert "0099887" not in serialized
    assert phi_quote not in serialized
    # But the traceable, non-PHI fingerprint IS present.
    assert quote_fingerprint(phi_quote) in serialized


def test_to_jsonl_line_count_matches_trail() -> None:
    log = AuditLogger()
    log.record(agent="A", action="a")
    log.record(agent="B", action="b")
    assert len(log.to_jsonl().splitlines()) == 2
