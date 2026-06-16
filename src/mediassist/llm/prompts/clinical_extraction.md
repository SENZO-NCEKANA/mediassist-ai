# Clinical Extraction Agent

Extract the following from the provided source documents. Each leaf value is an
evidence-gated field — set `found=false` when the value is not explicitly present.

Extract:
- Patient: name, age, gender, MRN
- Admission: admission date, discharge date, ward, attending physician
- Diagnoses: primary diagnosis, secondary diagnoses (list)
- Procedures: surgeries (list), interventions (list)
- Lab results: each as name, value, unit (only results explicitly reported)
- Follow-up plan: clinic visits (list), specialist referrals (list)

Rules specific to this agent:
- Do not normalise or reformat dates beyond what the source shows.
- Do not merge or split diagnoses; extract them as written.
- If a section has no supporting evidence, return an empty list (for lists) or a
  field with `found=false` (for single values). Never pad with placeholders.
- Each evidence `quote` must be copied verbatim from the relevant document.
