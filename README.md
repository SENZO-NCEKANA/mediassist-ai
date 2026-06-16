# MediAssist AI — Clinical Discharge Summary Agent

An agentic system that generates **discharge summary DRAFTS** from unstructured
healthcare records. Every output is a draft requiring clinician review and
approval — the system never produces a final medical document.

See [Claude.md](Claude.md) for the full specification and
`mossy-stargazing-kahn` (plan file) for the build plan.

## Safety model (non-negotiable)

- **Evidence-only generation.** Every datum is wrapped in an `Evidence`/`Field`
  pair. Anything not backed by a verbatim source quote renders as
  `[MISSING - CLINICIAN REVIEW REQUIRED]`. Fabrication is prevented at the
  render layer, not just by prompting.
- **Human in the loop.** Drafts are stamped `DISCHARGE SUMMARY DRAFT` and carry
  a `Clinician Review Required` section. The AI never signs, finalises, or
  approves.
- **Auditable & explainable.** Each output traces back to its source evidence.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Live LLM steps require `ANTHROPIC_API_KEY` (see `.env.example`).

## Status

Built incrementally, phase by phase. See the plan file for phase breakdown.
```
- Phase 1 — Foundation: Evidence/Field safety core ✅
```
