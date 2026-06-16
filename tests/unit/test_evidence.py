"""Tests for the evidence layer — the zero-hallucination safety core.

These are the most important tests in the system: they prove that nothing
renders to a clinician unless it is backed by a verbatim source quote.
"""

from __future__ import annotations

import pytest

from mediassist import MISSING_MARKER
from mediassist.models.evidence import Evidence, Field, render_field


# --- A verified field renders its value ---------------------------------------


def test_verified_field_renders_value() -> None:
    f = Field.verified(
        "2026-06-14",
        source_document_id="doc1",
        quote="Discharge Date: 2026-06-14",
        confidence=0.95,
    )
    assert f.is_verified is True
    assert f.value == "2026-06-14"
    assert f.render() == "2026-06-14"


# --- Missing / unverifiable fields render the MISSING marker -------------------


def test_missing_field_renders_marker() -> None:
    f = Field.missing()
    assert f.is_verified is False
    assert f.value is None
    assert f.render() == MISSING_MARKER


def test_none_field_renders_marker() -> None:
    assert render_field(None) == MISSING_MARKER


def test_found_claim_without_evidence_is_downgraded() -> None:
    # A model claiming found=True but supplying no evidence must NOT be trusted.
    f = Field(found=True, evidence=None)
    assert f.found is False
    assert f.is_verified is False
    assert f.render() == MISSING_MARKER


def test_found_with_value_but_no_quote_is_not_verified() -> None:
    # The fabrication-prevention rule: a value with no supporting quote is unsafe.
    f = Field(found=True, evidence=Evidence(value="Sepsis", quote=None, source_document_id="d1"))
    assert f.is_verified is False
    assert f.render() == MISSING_MARKER


def test_found_with_quote_but_no_value_is_not_verified() -> None:
    f = Field(found=True, evidence=Evidence(value=None, quote="some text", source_document_id="d1"))
    assert f.is_verified is False
    assert f.render() == MISSING_MARKER


def test_empty_string_value_is_not_verified() -> None:
    f = Field(found=True, evidence=Evidence(value="", quote="text", source_document_id="d1"))
    assert f.is_verified is False
    assert f.render() == MISSING_MARKER


# --- Evidence invariants ------------------------------------------------------


def test_evidence_is_verifiable_requires_value_and_quote() -> None:
    assert Evidence(value="x", quote="x found here").is_verifiable is True
    assert Evidence(value="x", quote=None).is_verifiable is False
    assert Evidence(value=None, quote="x").is_verifiable is False


def test_confidence_bounds_enforced() -> None:
    with pytest.raises(ValueError):
        Evidence(value="x", quote="x", confidence=1.5)
    with pytest.raises(ValueError):
        Evidence(value="x", quote="x", confidence=-0.1)


def test_evidence_is_frozen() -> None:
    e = Evidence(value="x", quote="x")
    with pytest.raises(Exception):
        e.value = "tampered"  # type: ignore[misc]
