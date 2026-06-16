"""CLI tests with an injected/monkeypatched pipeline (no LLM)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from mediassist.cli import app, run_summary
from mediassist.models.summary import DischargeSummaryDraft
from mediassist.models.tools import EscalationDecision
from mediassist.orchestrator import pipeline as pipeline_mod
from mediassist.orchestrator.pipeline import PipelineResult
from mediassist.orchestrator.state import PipelineState


class _FakePipeline:
    def run_from_files(self, files) -> PipelineResult:
        self.received = files
        return PipelineResult(
            halted=False,
            message=None,
            draft=DischargeSummaryDraft(
                markdown="# DISCHARGE SUMMARY DRAFT\n\nbody",
                has_missing=False,
                escalation_required=False,
            ),
            escalation=EscalationDecision(escalation_required=False, reasons=[]),
            state=PipelineState(documents=[]),
            audit_trail=(),
        )


def test_run_summary_builds_source_files(tmp_path: Path) -> None:
    f = tmp_path / "record.pdf"
    f.write_bytes(b"%PDF-1.4 fake")
    fake = _FakePipeline()

    result = run_summary([f], fake)

    assert result.draft.markdown.startswith("# DISCHARGE SUMMARY DRAFT")
    assert fake.received[0].document_id == "record.pdf"
    assert fake.received[0].media_type == "application/pdf"


def test_cli_run_command(tmp_path: Path, monkeypatch) -> None:
    f = tmp_path / "record.pdf"
    f.write_bytes(b"x")
    monkeypatch.setattr(
        pipeline_mod.DischargePipeline,
        "default",
        classmethod(lambda cls: _FakePipeline()),
    )
    result = CliRunner().invoke(app, ["run", str(f)])
    assert result.exit_code == 0
    assert "DISCHARGE SUMMARY DRAFT" in result.stdout


def test_cli_missing_file_errors() -> None:
    result = CliRunner().invoke(app, ["run", "/no/such/file.pdf"])
    assert result.exit_code == 2
