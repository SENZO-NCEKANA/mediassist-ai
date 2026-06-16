"""Tests for the LLM wrapper using a fake raw client (fully offline)."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import BaseModel

from mediassist.config import Settings
from mediassist.llm.client import LLMClient, LLMError, LLMRefusalError


class _Schema(BaseModel):
    name: str


class _Usage:
    def __init__(self, i: int, o: int) -> None:
        self.input_tokens = i
        self.output_tokens = o


class _StopDetails:
    def __init__(self, category: str, explanation: str) -> None:
        self.category = category
        self.explanation = explanation


class _Response:
    def __init__(
        self,
        *,
        parsed: Any,
        stop_reason: str = "end_turn",
        request_id: str | None = "req_123",
        usage: _Usage | None = None,
        model: str = "claude-opus-4-8",
        stop_details: Any = None,
    ) -> None:
        self.parsed_output = parsed
        self.stop_reason = stop_reason
        self._request_id = request_id
        self.usage = usage or _Usage(10, 5)
        self.model = model
        self.stop_details = stop_details


class _FakeMessages:
    def __init__(self, response: _Response) -> None:
        self._response = response
        self.last_kwargs: dict[str, Any] | None = None

    def parse(self, **kwargs: Any) -> _Response:
        self.last_kwargs = kwargs
        return self._response


class _FakeRaw:
    def __init__(self, response: _Response) -> None:
        self.messages = _FakeMessages(response)


def _settings() -> Settings:
    return Settings(model="claude-opus-4-8", max_tokens=16000)


def test_extract_returns_parsed_and_metadata() -> None:
    raw = _FakeRaw(_Response(parsed=_Schema(name="ok"), usage=_Usage(42, 7)))
    client = LLMClient(raw, settings=_settings())

    result = client.extract(system="sys", user_content="hello", schema=_Schema)

    assert result.parsed.name == "ok"
    assert result.request_id == "req_123"
    assert result.model == "claude-opus-4-8"
    assert result.stop_reason == "end_turn"
    assert result.usage.input_tokens == 42
    assert result.usage.output_tokens == 7


def test_extract_passes_expected_request_shape() -> None:
    raw = _FakeRaw(_Response(parsed=_Schema(name="ok")))
    client = LLMClient(raw, settings=_settings())

    client.extract(system="be safe", user_content="extract this", schema=_Schema)

    kwargs = raw.messages.last_kwargs
    assert kwargs is not None
    assert kwargs["model"] == "claude-opus-4-8"
    assert kwargs["max_tokens"] == 16000
    assert kwargs["thinking"] == {"type": "adaptive"}
    assert kwargs["system"] == "be safe"
    assert kwargs["output_format"] is _Schema
    assert kwargs["messages"] == [{"role": "user", "content": "extract this"}]


def test_extract_supports_vision_content_blocks() -> None:
    raw = _FakeRaw(_Response(parsed=_Schema(name="ok")))
    client = LLMClient(raw, settings=_settings())

    blocks = [
        {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": "..."}},
        {"type": "text", "text": "Extract the text."},
    ]
    client.extract(system="sys", user_content=blocks, schema=_Schema)

    assert raw.messages.last_kwargs["messages"][0]["content"] == blocks


def test_extract_respects_max_tokens_override() -> None:
    raw = _FakeRaw(_Response(parsed=_Schema(name="ok")))
    client = LLMClient(raw, settings=_settings())

    client.extract(system="s", user_content="u", schema=_Schema, max_tokens=512)

    assert raw.messages.last_kwargs["max_tokens"] == 512


def test_refusal_raises() -> None:
    raw = _FakeRaw(
        _Response(
            parsed=None,
            stop_reason="refusal",
            stop_details=_StopDetails("bio", "declined"),
        )
    )
    client = LLMClient(raw, settings=_settings())

    with pytest.raises(LLMRefusalError) as exc:
        client.extract(system="s", user_content="u", schema=_Schema)
    assert exc.value.category == "bio"
    assert exc.value.explanation == "declined"


def test_no_parsed_output_raises() -> None:
    raw = _FakeRaw(_Response(parsed=None, stop_reason="end_turn"))
    client = LLMClient(raw, settings=_settings())

    with pytest.raises(LLMError):
        client.extract(system="s", user_content="u", schema=_Schema)
