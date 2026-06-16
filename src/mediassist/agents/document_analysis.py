"""Document Analysis agent (classifies documents into the supported types)."""

from __future__ import annotations

from mediassist.agents.base import BaseAgent
from mediassist.models.planning import DocumentAnalysisResult


class DocumentAnalysisAgent(BaseAgent[DocumentAnalysisResult]):
    name = "Document Analysis Agent"
    action = "classify_documents"
    prompt_name = "document_analysis"
    schema = DocumentAnalysisResult

    def _audit_label(self, output: DocumentAnalysisResult) -> str:
        return f"classified {len(output.classifications)} documents"
