"""Clinical Extraction agent."""

from __future__ import annotations

from mediassist.agents.base import BaseAgent
from mediassist.models.clinical import ClinicalExtraction


class ClinicalExtractionAgent(BaseAgent[ClinicalExtraction]):
    name = "Clinical Extraction Agent"
    action = "extract_clinical_data"
    prompt_name = "clinical_extraction"
    schema = ClinicalExtraction

    def _audit_label(self, output: ClinicalExtraction) -> str:
        return f"extracted ({len(output.labs)} labs)"
