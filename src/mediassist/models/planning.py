"""Planner and Document Analysis output models."""

from __future__ import annotations

from pydantic import BaseModel

from mediassist.models.document import DocumentType


class ExecutionPlan(BaseModel):
    """Planner output: what we have, the order to process, tools, and gaps."""

    documents_found: list[str] = []
    priority_order: list[str] = []
    required_tools: list[str] = []
    missing_information: list[str] = []


class DocumentClassification(BaseModel):
    document_id: str
    doc_type: DocumentType
    rationale: str | None = None


class DocumentAnalysisResult(BaseModel):
    classifications: list[DocumentClassification] = []
