"""BaseAgent — the shared LLM-call + audit boilerplate for every agent.

A subclass declares its identity (``name``/``action``), the prompt file to load,
and the output ``schema``. :meth:`run` performs the structured extraction and
writes a single PHI-safe audit event (decision label + evidence references +
model/request-id/usage). Hooks let subclasses customise the audit label and
escalation flag without touching the call/audit plumbing.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from mediassist.audit.logger import AuditLogger, EvidenceRef, collect_evidence_refs
from mediassist.llm.client import LLMClient
from mediassist.llm.prompts import load_prompt

TOut = TypeVar("TOut", bound=BaseModel)


class BaseAgent(Generic[TOut]):
    """Base class for LLM-backed agents."""

    #: Human-readable agent name (used in the audit trail).
    name: str = "Agent"
    #: Short action label (used in the audit trail).
    action: str = "run"
    #: Name of the prompt file in ``llm/prompts`` (without extension).
    prompt_name: str = ""
    #: The Pydantic output schema this agent produces.
    schema: type[TOut]

    def __init__(self, llm: LLMClient, audit: AuditLogger) -> None:
        self._llm = llm
        self._audit = audit
        self._system = load_prompt(self.prompt_name)

    # --- Hooks subclasses may override ---------------------------------------

    def _audit_label(self, output: TOut) -> str | None:
        """A short, non-PHI decision label for the audit event."""
        return None

    def _audit_escalation(self, output: TOut) -> bool:
        """Whether this output should mark the audit event as an escalation."""
        return False

    def _evidence_refs(self, output: TOut) -> list[EvidenceRef]:
        """PHI-free evidence references for the audit event."""
        return collect_evidence_refs(output)

    # --- The single entry point ----------------------------------------------

    def run(self, context: str | Sequence[dict[str, Any]]) -> TOut:
        """Run the agent on the prepared context and record an audit event."""
        result = self._llm.extract(
            system=self._system,
            user_content=context,
            schema=self.schema,
        )
        output = result.parsed
        self._audit.record(
            agent=self.name,
            action=self.action,
            model=result.model,
            request_id=result.request_id,
            result=self._audit_label(output),
            evidence_refs=self._evidence_refs(output),
            escalation=self._audit_escalation(output),
            usage=result.usage,
        )
        return output
