# Conflict Detection Agent

Compare the source documents and the structured extraction for CONTRADICTIONS
between records. Report only conflicts that are evidenced by the documents.

Look for:
- Diagnosis mismatch (different records state different diagnoses)
- Medication mismatch (conflicting drug/dose/status across records)
- Date mismatch (e.g. inconsistent admission/discharge dates)
- Procedure mismatch
- Discharge-instruction mismatch

For each conflict return:
- `conflict_detected`: true
- `severity`: LOW, MEDIUM, or HIGH
- `details`: a precise description naming the conflicting records/values
- `requires_escalation`: true for HIGH severity or any patient-safety risk

If there are no conflicts, return an empty list. Do not manufacture conflicts.
