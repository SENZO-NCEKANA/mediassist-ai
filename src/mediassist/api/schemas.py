"""API request/response schemas (kept separate from domain models)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    media_type: str


class SummaryRequest(BaseModel):
    document_ids: list[str]


class SummaryResponse(BaseModel):
    run_id: str
    halted: bool
    message: str | None = None
    has_missing: bool = False
    escalation_required: bool = False
    escalation_reasons: list[str] = []
    draft: str | None = None


class AuditResponse(BaseModel):
    run_id: str
    events: list[dict]


class RunSummary(BaseModel):
    id: str
    created_at: datetime
    halted: bool
    has_missing: bool
    escalation_required: bool
