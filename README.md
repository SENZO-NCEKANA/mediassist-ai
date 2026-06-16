# MediAssist AI — Clinical Discharge Summary Agent

> An agentic AI system that drafts structured hospital **discharge summaries**
> from unstructured clinical records — built around a strict, evidence-only
> safety model so it assists clinicians without ever replacing their judgement.

[![Tests](https://img.shields.io/badge/tests-86%20passing-brightgreen)](#testing)
[![Python](https://img.shields.io/badge/python-3.12%2B-blue)](#tech-stack)
[![Code style: ruff](https://img.shields.io/badge/lint-ruff%2Fflake8-46a2f1)](#)

---

## ⚠️ Important disclaimer

MediAssist AI produces **DRAFTS ONLY**. Every output is explicitly marked as a
draft and **requires review, correction, and approval by a qualified
clinician** before any clinical use. The system:

- **never** produces a final medical document, signs, or approves a discharge;
- **never** fabricates information — anything it cannot verify against the source
  documents is rendered as `[MISSING - CLINICIAN REVIEW REQUIRED]`;
- is **not a medical device** and has not been clinically validated or
  regulatory-approved.

This repository contains **no real patient data**. The sample under
[`examples/`](examples/) is entirely fictional.

---

## Why it's safe by design

The core guarantee — *no fabrication* — is enforced **structurally**, not just by
prompting. Every extracted datum is wrapped in an `Evidence`/`Field` pair
([`src/mediassist/models/evidence.py`](src/mediassist/models/evidence.py)):

```python
class Evidence(BaseModel):
    value: str | None          # the extracted datum
    source_document_id: str | None
    quote: str | None          # the VERBATIM source span that supports it
    confidence: float

class Field(BaseModel):
    found: bool
    evidence: Evidence | None
```

A value is rendered into a draft **only** when it is backed by a concrete value
*and* a verbatim source quote. A model that claims `found=True` without evidence
is downgraded automatically. Everything else becomes the
`[MISSING - CLINICIAN REVIEW REQUIRED]` marker. Fabrication is therefore
impossible at the render layer, regardless of model behaviour — and the same
evidence trail powers full explainability ("why was this value included?").

---

## Key features

- **Evidence-only generation** with a structural anti-hallucination guarantee.
- **Seven-agent pipeline** orchestrated deterministically in a fixed order.
- **Clinical tools**: drug-interaction checking, lab-value interpretation
  (describe-only, never diagnostic), and safety escalation.
- **OCR pipeline**: native PDF text extraction (`pdfplumber`) with a
  vision-OCR fallback to Claude for scanned/low-quality documents.
- **Medication reconciliation** that never infers changes (`REASON_UNCLEAR`
  when unsupported).
- **Conflict detection** and **safety validation** across records.
- **Escalation** on critical labs, severe interactions, conflicts, and pending
  results.
- **PHI-safe audit trail** — every agent/tool action is logged with evidence
  *fingerprints*, never raw quotes.
- **`MAX_ITERATIONS` guard** halts runaway execution.
- **Security**: at-rest encryption (Fernet) for documents and drafts;
  role-based access control on the API.
- **Interfaces**: FastAPI service, CLI, and Docker.

---

## Architecture

```
                         Source documents (PDF / image)
                                      │
                            ┌─────────▼─────────┐
                            │   OCR pipeline     │  pdfplumber → quality check
                            │ (vision fallback)  │  → Claude vision if needed
                            └─────────┬─────────┘
                                      │  ExtractedDocument(s)
                                      ▼
   Planner ─► Document Analysis ─► Clinical Extraction ─► Lab Reference tool
        └─► Medication Reconciliation ─► Drug Interaction tool ─► Conflict
            Detection ─► Safety Validation ─► Escalation tool ─► Summary Generator
                                      │
                                      ▼
                    DISCHARGE SUMMARY DRAFT  +  escalations  +  PHI-safe audit
```

| Stage | Responsibility |
|-------|----------------|
| **Planner** | Prioritises documents, decides required tools, flags missing info |
| **Document Analysis** | Classifies each document into the supported clinical types |
| **Clinical Extraction** | Patient / admission / diagnoses / procedures / labs / follow-up — all evidence-gated |
| **Medication Reconciliation** | Classifies each drug: `NEW` / `STOPPED` / `DOSE_CHANGED` / `CONTINUED` / `REASON_UNCLEAR` |
| **Conflict Detection** | Finds cross-record contradictions with severity |
| **Safety Validation** | Flags missing data, contradictions, pending investigations |
| **Summary Generator** | **Deterministic** renderer (no LLM) — assembles the draft, applies the MISSING rule |

The pipeline runs the model **`claude-opus-4-8`** with adaptive thinking and
schema-validated structured outputs. The Summary Generator is intentionally a
pure code renderer so the final document can never contain model-fabricated text.

---

## Tech stack

Python 3.12+ · Pydantic v2 · FastAPI · SQLAlchemy 2 · `anthropic` SDK ·
pdfplumber · cryptography (Fernet) · Typer · pytest · Docker.

## Project structure

```
src/mediassist/
├── config.py            # env-driven settings
├── llm/                 # Anthropic client wrapper + agent prompts
├── models/              # Pydantic domain models (Evidence/Field core)
├── ocr/                 # pdfplumber + vision-OCR fallback + quality check
├── agents/              # the 7 agents + deterministic summary renderer
├── tools/               # drug-interaction, lab-reference, escalation (+ JSON data)
├── orchestrator/        # sequential pipeline + MAX_ITERATIONS guard
├── audit/               # PHI-safe audit logging
├── db/                  # encryption, ORM models, storage service
├── api/                 # FastAPI app, routes, RBAC dependencies
└── cli.py               # `mediassist run <file>`
tests/                   # 86 unit + integration tests (run fully offline)
examples/                # synthetic sample record + generator
docker/                  # Dockerfile + docker-compose
```

---

## Getting started

```bash
git clone https://github.com/SENZO-NCEKANA/mediassist-ai.git
cd mediassist-ai

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env        # then edit .env (see Configuration below)
pytest -q                   # 86 tests, fully offline
```

Generate a persistent at-rest encryption key and add it to `.env`:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Configuration

All settings load from the environment / `.env` (see
[`.env.example`](.env.example)).

| Variable | Default | Purpose |
|----------|---------|---------|
| `ANTHROPIC_API_KEY` | — | Required for live runs (OCR vision + the LLM agents) |
| `MEDIASSIST_MODEL` | `claude-opus-4-8` | Model for all agents and the vision fallback |
| `MEDIASSIST_MAX_ITERATIONS` | `20` | Hard cap on orchestrator steps |
| `MEDIASSIST_DATABASE_URL` | `sqlite:///./mediassist.db` | Persistence (SQLite dev; Postgres-ready) |
| `MEDIASSIST_ENCRYPTION_KEY` | — | Fernet key for at-rest encryption (set for persistence) |
| `MEDIASSIST_API_KEY` | — | Optional API key for RBAC (when set, required on requests) |

> Secrets are never committed: `.env` is git-ignored.

---

## Usage

### API

```bash
uvicorn mediassist.api.main:app --reload
# Interactive docs: http://127.0.0.1:8000/docs
```

All endpoints require an `X-Role: clinician` (or `admin`) header.

```bash
# 1) Upload a record (stored encrypted at rest)
curl -X POST http://127.0.0.1:8000/documents \
  -H "X-Role: clinician" \
  -F "file=@examples/sample_admission_note.pdf;type=application/pdf"

# 2) Generate a draft (use the document_id from step 1)
curl -X POST http://127.0.0.1:8000/summaries \
  -H "X-Role: clinician" -H "Content-Type: application/json" \
  -d '{"document_ids":["<DOC_ID>"]}'

# 3) Retrieve the PHI-free audit trail (use the run_id from step 2)
curl http://127.0.0.1:8000/audit/<RUN_ID> -H "X-Role: clinician"
```

| Method & path | Description |
|---------------|-------------|
| `GET /health` | Liveness check |
| `POST /documents` | Upload a source document (encrypted at rest) |
| `POST /summaries` | Run the pipeline over stored documents → draft + escalations |
| `GET /audit/{run_id}` | Retrieve the decrypted, PHI-free audit trail |

### CLI

```bash
mediassist run examples/sample_admission_note.pdf
```

### Docker

```bash
ANTHROPIC_API_KEY=... MEDIASSIST_ENCRYPTION_KEY=... \
  docker compose -f docker/docker-compose.yml up --build
```

---

## Testing

```bash
pytest -q     # 86 tests, no network/API key required
```

The suite uses a mocked LLM throughout, so the entire pipeline — including the
zero-hallucination, PHI-safety, escalation, and iteration-limit guarantees — is
verified offline. Live model calls (OCR vision + agents) require
`ANTHROPIC_API_KEY` and account credits.

---

## Security & PHI handling

- **At-rest encryption** — uploaded documents and generated drafts are encrypted
  with Fernet before they reach the database
  ([`db/crypto.py`](src/mediassist/db/crypto.py)).
- **PHI-free audit log** — actions are logged with one-way evidence
  *fingerprints* (SHA-256), never the raw quote text, satisfying "capture
  inputs/outputs" *and* "never store PHI in logs" simultaneously.
- **Role-based access control** — API requests require a permitted role (and an
  API key when configured).
- **No secrets or PHI in the repo** — `.env` and local databases are git-ignored.

---

## Roadmap

Planned enhancements (interfaces are already designed to swap in real sources):

- Validated clinical knowledge bases (RxNorm / SAHPRA medication data, lab
  catalogues) behind the existing tool interfaces.
- ICD-10 / SNOMED CT coding; FHIR / HL7 interoperability.
- Hospital EMR integration and a multi-agent supervisor.
- Clinical risk scoring and adverse-drug-event prediction.

---

## License

No license has been declared yet. Until a license is added, all rights are
reserved by the author. Open an issue if you'd like to use or contribute.
