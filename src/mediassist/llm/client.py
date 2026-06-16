"""A thin, mockable wrapper over the Anthropic Messages API.

Every agent goes through :class:`LLMClient.extract`, which performs a structured
(schema-validated) call and returns a typed result plus the metadata the audit
trail needs (model, request id, token usage). Keeping the SDK surface in one
place makes the rest of the system trivial to unit-test: tests inject a fake
"raw client" exposing ``messages.parse`` and never touch the network.

Design choices grounded in the Anthropic Python SDK:
- ``messages.parse(..., output_format=PydanticModel)`` for structured outputs.
- ``thinking={"type": "adaptive"}`` (the supported mode on claude-opus-4-8).
- ``stop_reason == "refusal"`` is surfaced as :class:`LLMRefusalError`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Generic, Protocol, TypeVar

from pydantic import BaseModel

from mediassist.config import Settings, get_settings

if TYPE_CHECKING:
    from collections.abc import Sequence

T = TypeVar("T", bound=BaseModel)


# --- Errors -------------------------------------------------------------------


class LLMError(RuntimeError):
    """Generic LLM-layer failure (e.g. no parsed output returned)."""


class LLMRefusalError(LLMError):
    """The model declined the request for safety reasons (``stop_reason == 'refusal'``)."""

    def __init__(self, category: str | None, explanation: str | None) -> None:
        self.category = category
        self.explanation = explanation
        super().__init__(f"Model refused request (category={category}): {explanation}")


# --- Result types -------------------------------------------------------------


@dataclass(frozen=True)
class TokenUsage:
    """Token accounting for one call — recorded in the audit trail (no PHI)."""

    input_tokens: int = 0
    output_tokens: int = 0

    @classmethod
    def from_raw(cls, usage: Any) -> TokenUsage:
        return cls(
            input_tokens=int(getattr(usage, "input_tokens", 0) or 0),
            output_tokens=int(getattr(usage, "output_tokens", 0) or 0),
        )


@dataclass(frozen=True)
class LLMResult(Generic[T]):
    """A validated structured response plus audit metadata."""

    parsed: T
    model: str
    request_id: str | None
    stop_reason: str | None
    usage: TokenUsage


# --- Raw client protocol (duck-typed seam) ------------------------------------


class _MessagesAPI(Protocol):
    def parse(self, **kwargs: Any) -> Any: ...


class RawClient(Protocol):
    """The minimal surface of ``anthropic.Anthropic`` that this wrapper uses."""

    messages: _MessagesAPI


# --- The wrapper --------------------------------------------------------------


class LLMClient:
    """Structured-output access to Claude, with audit-friendly results."""

    def __init__(self, raw: RawClient, settings: Settings | None = None) -> None:
        self._raw = raw
        self._settings = settings or get_settings()

    @classmethod
    def default(cls, settings: Settings | None = None) -> LLMClient:
        """Build an :class:`LLMClient` backed by a real Anthropic client.

        The ``anthropic`` import is deferred so that offline/unit-test code paths
        (which inject a fake raw client) never require the SDK to be installed.
        """
        settings = settings or get_settings()
        import anthropic  # local import: keeps the module import-light

        kwargs: dict[str, Any] = {}
        if settings.anthropic_api_key:
            kwargs["api_key"] = settings.anthropic_api_key
        return cls(anthropic.Anthropic(**kwargs), settings=settings)

    def extract(
        self,
        *,
        system: str,
        user_content: str | Sequence[dict[str, Any]],
        schema: type[T],
        max_tokens: int | None = None,
    ) -> LLMResult[T]:
        """Run a schema-validated extraction.

        ``user_content`` may be a plain string or a list of content blocks (e.g.
        a document/image block plus a text block for the vision-OCR fallback).
        """
        response = self._raw.messages.parse(
            model=self._settings.model,
            max_tokens=max_tokens or self._settings.max_tokens,
            thinking={"type": "adaptive"},
            system=system,
            messages=[{"role": "user", "content": user_content}],
            output_format=schema,
        )

        stop_reason = getattr(response, "stop_reason", None)
        if stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            raise LLMRefusalError(
                category=getattr(details, "category", None),
                explanation=getattr(details, "explanation", None),
            )

        parsed = getattr(response, "parsed_output", None)
        if parsed is None:
            raise LLMError(
                f"Model returned no parsed output (stop_reason={stop_reason!r})."
            )

        return LLMResult(
            parsed=parsed,
            model=getattr(response, "model", self._settings.model),
            request_id=getattr(response, "_request_id", None),
            stop_reason=stop_reason,
            usage=TokenUsage.from_raw(getattr(response, "usage", None)),
        )
