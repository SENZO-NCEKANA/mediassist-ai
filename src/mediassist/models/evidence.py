"""The evidence layer — the structural backbone of the zero-hallucination policy.

Every datum the system extracts is wrapped in a :class:`Field`, which either
carries verifiable :class:`Evidence` (a value plus the verbatim source span that
supports it) or is explicitly marked *not found*.

The render rules here are deliberately defensive: even if an upstream model
*claims* a value was found, it is only rendered when it is backed by a non-empty
verbatim ``quote`` and a concrete ``value``. Anything else renders as
``[MISSING - CLINICIAN REVIEW REQUIRED]``. Fabrication is therefore impossible
at the render layer, independent of model behaviour.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict
from pydantic import Field as PydanticField
from pydantic import model_validator

from mediassist import MISSING_MARKER


class Evidence(BaseModel):
    """A value together with the source span that justifies it.

    ``value`` is the extracted datum (a date, name, diagnosis, ...). ``quote`` is
    the verbatim text from the source document that supports it — this is what
    makes the value verifiable and explainable. A value with no supporting quote
    is treated as unverified and will not be rendered.
    """

    model_config = ConfigDict(frozen=True)

    value: str | None = None
    source_document_id: str | None = None
    quote: str | None = None
    confidence: float = PydanticField(default=0.0, ge=0.0, le=1.0)

    @property
    def is_verifiable(self) -> bool:
        """True only when there is both a concrete value and a supporting quote."""
        return bool(self.value) and bool(self.quote)


class Field(BaseModel):
    """A possibly-present datum.

    ``found`` is the model's claim; ``evidence`` is the proof. The
    :meth:`is_verified` rule — not ``found`` alone — governs whether the value is
    ever shown to a clinician.
    """

    found: bool = False
    evidence: Evidence | None = None

    @model_validator(mode="after")
    def _evidence_required_when_found(self) -> Field:
        # A claim of "found" without any evidence object is incoherent; downgrade
        # it rather than trusting the claim.
        if self.found and self.evidence is None:
            object.__setattr__(self, "found", False)
        return self

    @property
    def is_verified(self) -> bool:
        """The single source of truth for "is this safe to render?".

        Requires the claim (``found``), an evidence object, and that the evidence
        is actually verifiable (concrete value + verbatim quote).
        """
        return self.found and self.evidence is not None and self.evidence.is_verifiable

    @property
    def value(self) -> str | None:
        """The verified value, or ``None`` if not verified."""
        return self.evidence.value if self.is_verified else None

    def render(self) -> str:
        """Render for inclusion in a draft: the value, or the MISSING marker."""
        return self.value if self.is_verified else MISSING_MARKER

    # --- Convenience constructors -------------------------------------------------

    @classmethod
    def missing(cls) -> Field:
        """An explicitly-not-found field."""
        return cls(found=False, evidence=None)

    @classmethod
    def verified(
        cls,
        value: str,
        *,
        source_document_id: str,
        quote: str,
        confidence: float = 1.0,
    ) -> Field:
        """A field backed by source evidence."""
        return cls(
            found=True,
            evidence=Evidence(
                value=value,
                source_document_id=source_document_id,
                quote=quote,
                confidence=confidence,
            ),
        )


def render_field(field: Field | None) -> str:
    """Render any field (or ``None``) to a draft-safe string."""
    if field is None:
        return MISSING_MARKER
    return field.render()
