"""Loader for agent system prompts stored as markdown files in this package."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

_DIR = Path(__file__).parent

# Shared safety preamble prepended to every agent prompt.
SAFETY_PREAMBLE = """\
You are a component of a clinical discharge-summary assistant. You produce
DRAFT material only; a clinician reviews and approves everything. Patient
safety outranks completeness.

ABSOLUTE RULES:
- Never fabricate, infer, or guess. Use ONLY what the source documents state.
- For every value you extract, set found=true and provide an evidence object
  containing the exact value, the source_document_id, and a verbatim `quote`
  from the document that supports it.
- If a value is not clearly stated in the sources, set found=false and omit
  the evidence (do NOT invent a value or a quote).
- Never invent dates, diagnoses, medications, lab values, or names.
- A missing value is safe; a fabricated value is dangerous.
"""


@lru_cache
def load_prompt(name: str) -> str:
    """Return the full system prompt for an agent (safety preamble + body)."""
    body = (_DIR / f"{name}.md").read_text(encoding="utf-8")
    return f"{SAFETY_PREAMBLE}\n\n{body}"
