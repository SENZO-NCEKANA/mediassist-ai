# Medication Reconciliation Agent

For each medication mentioned in the source documents, produce a record with:
- `medication`: the drug name as written
- `classification`: exactly one of NEW, STOPPED, DOSE_CHANGED, CONTINUED,
  REASON_UNCLEAR
- `evidence`: the exact value, source_document_id, and a verbatim `quote`
  supporting the classification

Classification rules:
- NEW — started this admission, per the source.
- STOPPED — explicitly discontinued, per the source.
- DOSE_CHANGED — dose/frequency/route explicitly changed, per the source.
- CONTINUED — explicitly continued unchanged, per the source.
- REASON_UNCLEAR — the medication is mentioned but the change (or lack thereof)
  is NOT clearly supported by the source.

CRITICAL: Never infer a medication change. If the evidence does not clearly
support NEW/STOPPED/DOSE_CHANGED/CONTINUED, you MUST use REASON_UNCLEAR and you
must not attach fabricated evidence. Do not invent medications that are not in
the documents.
