"""PHI-safe audit logging.

The spec requires capturing every action's inputs/outputs *and* never storing
patient data in logs. We resolve that tension by logging **evidence references**
instead of raw evidence: an :class:`EvidenceRef` records *which* document a value
came from and a one-way fingerprint of the supporting quote — never the quote
text itself (which may contain PHI). The raw quote lives only in the encrypted
store; explainability is served by resolving a reference back to that store on
authorised access.

Audit events therefore carry only structured, non-PHI fields: agent/action
names, model + request id, tool name, a short decision label (e.g.
``"DOSE_CHANGED"``), evidence references, confidence, escalation flags, and token
counts.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict

from mediassist.llm.client import TokenUsage
from mediassist.models.evidence import Evidence, Field

# Length of the hex fingerprint kept for a quote. Enough to dedupe / verify
# integrity; not reversible to the original text.
_FINGERPRINT_LEN = 16


def quote_fingerprint(quote: str) -> str:
    """A one-way fingerprint of a source quote (no PHI is recoverable)."""
    return hashlib.sha256(quote.encode("utf-8")).hexdigest()[:_FINGERPRINT_LEN]


class EvidenceRef(BaseModel):
    """A PHI-free pointer to a piece of source evidence."""

    model_config = ConfigDict(frozen=True)

    source_document_id: str | None = None
    quote_fingerprint: str | None = None
    confidence: float = 0.0

    @classmethod
    def from_field(cls, field: Field) -> EvidenceRef | None:
        """Build a reference from a verified field, or ``None`` if unverified."""
        if not field.is_verified or field.evidence is None:
            return None
        return cls.from_evidence(field.evidence)

    @classmethod
    def from_evidence(cls, evidence: Evidence | None) -> EvidenceRef | None:
        """Build a reference from verifiable evidence, or ``None`` otherwise."""
        if evidence is None or not evidence.is_verifiable:
            return None
        return cls(
            source_document_id=evidence.source_document_id,
            quote_fingerprint=quote_fingerprint(evidence.quote or ""),
            confidence=evidence.confidence,
        )


def collect_evidence_refs(obj: object) -> list[EvidenceRef]:
    """Recursively gather PHI-free evidence references from any model tree.

    Walks Pydantic models, lists, and tuples, emitting one :class:`EvidenceRef`
    per verified :class:`Field` or verifiable :class:`Evidence`. Because it only
    ever records fingerprints (never raw quotes), the result is safe to log.
    """
    refs: list[EvidenceRef] = []
    if isinstance(obj, Field):
        ref = EvidenceRef.from_field(obj)
        if ref is not None:
            refs.append(ref)
    elif isinstance(obj, Evidence):
        ref = EvidenceRef.from_evidence(obj)
        if ref is not None:
            refs.append(ref)
    elif isinstance(obj, BaseModel):
        for field_name in type(obj).model_fields:
            refs.extend(collect_evidence_refs(getattr(obj, field_name)))
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            refs.extend(collect_evidence_refs(item))
    return refs


class AuditEvent(BaseModel):
    """One immutable audit record. Contains no PHI by construction."""

    model_config = ConfigDict(frozen=True)

    agent: str
    action: str
    timestamp: datetime
    model: str | None = None
    request_id: str | None = None
    tool: str | None = None
    # A short decision/classification label — NOT free-form patient text.
    result: str | None = None
    evidence_refs: tuple[EvidenceRef, ...] = ()
    confidence: float | None = None
    escalation: bool = False
    input_tokens: int = 0
    output_tokens: int = 0


class AuditLogger:
    """Collects an append-only, in-memory trail of audit events.

    Persistence to an encrypted, append-only store is wired in a later phase;
    this skeleton is the in-process source of truth a single pipeline run uses.
    """

    def __init__(self) -> None:
        self._trail: list[AuditEvent] = []

    @property
    def trail(self) -> tuple[AuditEvent, ...]:
        return tuple(self._trail)

    def record(
        self,
        *,
        agent: str,
        action: str,
        model: str | None = None,
        request_id: str | None = None,
        tool: str | None = None,
        result: str | None = None,
        evidence_refs: Iterable[EvidenceRef] | None = None,
        confidence: float | None = None,
        escalation: bool = False,
        usage: TokenUsage | None = None,
    ) -> AuditEvent:
        """Append a new audit event and return it."""
        event = AuditEvent(
            agent=agent,
            action=action,
            timestamp=datetime.now(timezone.utc),
            model=model,
            request_id=request_id,
            tool=tool,
            result=result,
            evidence_refs=tuple(evidence_refs or ()),
            confidence=confidence,
            escalation=escalation,
            input_tokens=usage.input_tokens if usage else 0,
            output_tokens=usage.output_tokens if usage else 0,
        )
        self._trail.append(event)
        return event

    def to_jsonl(self) -> str:
        """Serialise the trail as newline-delimited JSON (PHI-free)."""
        return "\n".join(e.model_dump_json() for e in self._trail)
