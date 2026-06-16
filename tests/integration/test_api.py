"""API tests via TestClient with overridden dependencies (offline).

Uses an in-memory DB and a fake pipeline so the web layer, storage, encryption,
and RBAC are exercised without a real LLM.
"""

from __future__ import annotations

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from mediassist.api import deps
from mediassist.api.main import create_app
from mediassist.audit.logger import AuditLogger
from mediassist.db import models  # noqa: F401  (register tables)
from mediassist.db.crypto import Crypto
from mediassist.db.models import StoredDocument, SummaryRun
from mediassist.db.session import Base
from mediassist.llm.client import LLMError
from mediassist.models.summary import DischargeSummaryDraft
from mediassist.models.tools import EscalationDecision
from mediassist.orchestrator.pipeline import PipelineResult
from mediassist.orchestrator.state import PipelineState

CLINICIAN = {"X-Role": "clinician"}
DRAFT_TEXT = (
    "# DISCHARGE SUMMARY DRAFT\n\nPatient: Jane Roe\n\n"
    "## Clinician Review Required\nReview before use."
)


class _FakePipeline:
    def run_from_files(self, files) -> PipelineResult:
        audit = AuditLogger()
        audit.record(agent="Planner Agent", action="build_plan", result="1 docs")
        audit.record(
            agent="Discharge Summary Generator",
            action="render_draft",
            result="has_missing=True",
        )
        draft = DischargeSummaryDraft(
            markdown=DRAFT_TEXT, has_missing=True, escalation_required=True
        )
        esc = EscalationDecision(
            escalation_required=True,
            reasons=["Critical lab value: creatinine = 450 umol/L."],
        )
        return PipelineResult(
            halted=False,
            message=None,
            draft=draft,
            escalation=esc,
            state=PipelineState(documents=[]),
            audit_trail=audit.trail,
        )


@pytest.fixture
def ctx():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, future=True)
    crypto = Crypto(Fernet.generate_key().decode())

    def _session():
        s = TestingSession()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    app = create_app()
    app.dependency_overrides[deps.get_session] = _session
    app.dependency_overrides[deps.get_crypto] = lambda: crypto
    app.dependency_overrides[deps.get_pipeline] = lambda: _FakePipeline()
    # TestClient is created without `with`, so the file-DB lifespan does not run.
    client = TestClient(app)
    return client, TestingSession, crypto


def _upload(client, data: bytes = b"PDF bytes with SECRET_PHI_TOKEN inside"):
    return client.post(
        "/documents",
        files={"file": ("record.pdf", data, "application/pdf")},
        headers=CLINICIAN,
    )


# --- Tests --------------------------------------------------------------------


def test_health(ctx) -> None:
    client, _, _ = ctx
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_upload_requires_role(ctx) -> None:
    client, _, _ = ctx
    r = client.post(
        "/documents",
        files={"file": ("r.pdf", b"x", "application/pdf")},
    )
    assert r.status_code == 403


def test_full_flow_upload_summary_audit(ctx) -> None:
    client, _, _ = ctx

    up = _upload(client)
    assert up.status_code == 200
    doc_id = up.json()["document_id"]

    summ = client.post(
        "/summaries", json={"document_ids": [doc_id]}, headers=CLINICIAN
    )
    assert summ.status_code == 200
    body = summ.json()
    assert "DISCHARGE SUMMARY DRAFT" in body["draft"]
    assert body["escalation_required"] is True
    assert body["escalation_reasons"]
    run_id = body["run_id"]

    aud = client.get(f"/audit/{run_id}", headers=CLINICIAN)
    assert aud.status_code == 200
    events = aud.json()["events"]
    assert any(e["agent"] == "Planner Agent" for e in events)


def test_summary_unknown_document_404(ctx) -> None:
    client, _, _ = ctx
    r = client.post(
        "/summaries", json={"document_ids": ["does-not-exist"]}, headers=CLINICIAN
    )
    assert r.status_code == 404


def test_audit_unknown_run_404(ctx) -> None:
    client, _, _ = ctx
    r = client.get("/audit/nope", headers=CLINICIAN)
    assert r.status_code == 404


def test_document_is_encrypted_at_rest(ctx) -> None:
    client, TestingSession, crypto = ctx
    raw = b"PDF bytes with SECRET_PHI_TOKEN inside"
    doc_id = _upload(client, raw).json()["document_id"]

    with TestingSession() as s:
        row = s.get(StoredDocument, doc_id)
        assert row is not None
        # Stored bytes are ciphertext, not the plaintext PHI.
        assert b"SECRET_PHI_TOKEN" not in row.content
        assert row.content != raw
        # ...but decrypt to the original.
        assert crypto.decrypt(row.content) == raw


class _FailingPipeline:
    def run_from_files(self, files):
        raise LLMError("simulated upstream failure (e.g. no credits)")


def test_summary_upstream_error_returns_502(ctx) -> None:
    client, _, _ = ctx
    # Swap in a pipeline that fails like a real LLM/billing error would.
    client.app.dependency_overrides[deps.get_pipeline] = lambda: _FailingPipeline()
    doc_id = _upload(client).json()["document_id"]
    r = client.post(
        "/summaries", json={"document_ids": [doc_id]}, headers=CLINICIAN
    )
    assert r.status_code == 502
    assert "Upstream model error" in r.json()["detail"]


def test_draft_is_encrypted_at_rest(ctx) -> None:
    client, TestingSession, crypto = ctx
    doc_id = _upload(client).json()["document_id"]
    run_id = client.post(
        "/summaries", json={"document_ids": [doc_id]}, headers=CLINICIAN
    ).json()["run_id"]

    with TestingSession() as s:
        row = s.get(SummaryRun, run_id)
        assert row is not None
        assert b"Jane Roe" not in row.draft_ciphertext
        assert crypto.decrypt_text(row.draft_ciphertext) == DRAFT_TEXT
