"""MediAssist AI — Clinical Discharge Summary Agent.

Generates discharge summary DRAFTS that always require clinician review.
The system never produces a final medical document.
"""

__version__ = "1.0.0"

# The canonical marker for any datum that cannot be verified from source evidence.
MISSING_MARKER = "[MISSING - CLINICIAN REVIEW REQUIRED]"
