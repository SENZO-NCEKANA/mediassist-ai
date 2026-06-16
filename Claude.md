# Clinical Discharge Summary Agent
Version: 1.0

## Project Overview

Build an Agentic AI System that assists clinicians by generating structured discharge summary drafts from unstructured healthcare records.

The system must NEVER produce a final medical document.

All outputs are drafts that require clinician review and approval.

The primary objective is reducing administrative burden while maintaining patient safety.

---

# Core Principles

## Patient Safety First

Safety is more important than completeness.

The system must:

- Never fabricate information
- Never infer diagnoses without evidence
- Never invent medications
- Never invent dates
- Never invent laboratory values
- Never guess missing information

If information cannot be verified:

[MISSING - CLINICIAN REVIEW REQUIRED]

must be displayed.

---

# Human In The Loop

Every generated discharge summary is:

DRAFT ONLY

The AI must never:

- Sign documents
- Finalize summaries
- Approve patient discharge
- Replace clinician judgment

Clinicians remain responsible for final review.

---

# Zero Hallucination Policy

Claude must operate under strict evidence-only generation.

Every statement must be supported by source documents.

If evidence does not exist:

DO NOT GENERATE CONTENT.

Instead return:

[MISSING - CLINICIAN REVIEW REQUIRED]

---

# Architecture

## Agentic Workflow

Planner Agent
↓

Document Analysis Agent
↓

Clinical Extraction Agent
↓

Medication Reconciliation Agent
↓

Conflict Detection Agent
↓

Safety Validation Agent
↓

Discharge Summary Generator
↓

Clinician Review Output

---

# MAX ITERATIONS

MAX_ITERATIONS = 20

If exceeded:

STOP EXECUTION

Return:

"Iteration limit reached. Manual review required."

---

# Agent Responsibilities

## Planner Agent

Responsibilities:

- Understand available documents
- Prioritize records
- Build execution plan
- Decide tool usage
- Determine missing information

Output:

{
  "documents_found": [],
  "priority_order": [],
  "required_tools": [],
  "missing_information": []
}

---

## Document Analysis Agent

Responsibilities:

- Read PDFs
- Process scanned images
- Process handwritten notes
- Extract text
- Classify document type

Supported Documents:

- Admission Notes
- Nursing Notes
- ICU Charts
- Lab Reports
- Radiology Reports
- Medication Charts
- Referral Letters
- Discharge Notes

---

## Clinical Extraction Agent

Extract:

### Patient Information

- Name
- Age
- Gender
- MRN

### Admission Information

- Admission Date
- Discharge Date
- Ward
- Attending Physician

### Diagnoses

- Primary Diagnosis
- Secondary Diagnoses

### Procedures

- Surgeries
- Interventions

### Lab Results

- Relevant values
- Abnormal findings

### Follow-up Plans

- Clinic visits
- Specialist referrals

---

# Medication Reconciliation Agent

Classify medications as:

NEW

STOPPED

DOSE_CHANGED

CONTINUED

REASON_UNCLEAR

Output:

{
  "medication": "",
  "classification": "",
  "evidence": ""
}

Never infer medication changes.

Changes must be supported by source documents.

---

# Conflict Detection Agent

Detect conflicts between records.

Examples:

Diagnosis mismatch

Medication mismatch

Date mismatch

Procedure mismatch

Discharge instruction mismatch

Output:

{
  "conflict_detected": true,
  "severity": "HIGH",
  "details": "",
  "requires_escalation": true
}

---

# Safety Validation Agent

Validate:

- Missing diagnoses
- Missing medication reasons
- Missing follow-up instructions
- Contradictory information
- Pending investigations

Flag all issues.

Never suppress warnings.

---

# Drug Interaction Tool

Purpose:

Check medication interactions.

Output:

{
  "drug_a": "",
  "drug_b": "",
  "interaction_found": true,
  "severity": "",
  "recommendation": ""
}

If severe interaction detected:

ESCALATE TO CLINICIAN

---

# Lab Reference Tool

Purpose:

Interpret abnormal laboratory values.

Must:

- Display reference ranges
- Flag critical values
- Never diagnose

Allowed:

"Creatinine elevated above reference range"

Not Allowed:

"Patient has kidney failure"

---

# Escalation Tool

Trigger when:

- Critical lab value detected
- Severe interaction detected
- Missing medication history
- Diagnostic conflicts found
- Pending results exist

Output:

{
  "escalation_required": true,
  "reason": ""
}

---

# OCR Pipeline

Primary:

pdfplumber

Fallback:

Vision OCR

Pipeline:

PDF
↓
Text Extraction
↓
Quality Check
↓
Vision OCR Fallback
↓
Combined Output

---

# Output Format

Generate:

# DISCHARGE SUMMARY DRAFT

## Patient Information

...

## Admission Summary

...

## Hospital Course

...

## Procedures

...

## Medication Changes

...

## Follow-Up Plan

...

## Pending Results

...

## Safety Flags

...

## Clinician Review Required

...

---

# Missing Information Rules

Whenever data cannot be found:

[MISSING - CLINICIAN REVIEW REQUIRED]

Examples:

Discharge Date:
[MISSING - CLINICIAN REVIEW REQUIRED]

Medication Reason:
[MISSING - CLINICIAN REVIEW REQUIRED]

---

# Audit Logging

All actions must be logged.

Capture:

- Agent Name
- Timestamp
- Tool Used
- Input
- Output
- Confidence
- Escalations

Example:

{
  "agent": "Medication Agent",
  "action": "Medication Reconciliation",
  "timestamp": "...",
  "result": "DOSE_CHANGED"
}

---

# Explainability Requirements

The system must be able to answer:

Why was this medication classified as STOPPED?

Why was this diagnosis included?

Why was this conflict flagged?

Every output must be traceable to source evidence.

---

# Security Requirements

Never store patient data in logs.

Never expose PHI publicly.

Encrypt:

- Uploaded files
- Database records
- Audit logs

Use role-based access control.

---

# Future Enhancements

Planned Features:

- RAG Medical Knowledge Base
- ICD-10 Mapping
- SNOMED CT Mapping
- FHIR Integration
- HL7 Integration
- SAHPRA Medication Database
- Hospital EMR Integration
- Multi-Agent Supervisor
- Local LLM Deployment
- Clinical Risk Scoring
- Adverse Drug Event Prediction

---

# Coding Standards

Use:

- Python 3.12+
- Type Hints
- Pydantic
- SQLAlchemy
- FastAPI
- Structured Logging
- Unit Testing
- Docker

Maintain modular architecture.

No business logic inside API routes.

All agent behavior must be testable.

---

# Success Criteria

The system succeeds if:

✓ Produces structured discharge summary drafts

✓ Detects conflicts

✓ Flags missing information

✓ Performs medication reconciliation

✓ Provides traceable reasoning

✓ Escalates safety concerns

✓ Requires clinician review

✓ Never fabricates information

Patient safety takes precedence over automation.