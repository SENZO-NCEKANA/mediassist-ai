"""Command-line interface for local, end-to-end runs.

    mediassist run path/to/record.pdf [more.pdf ...]

Prints the discharge summary DRAFT to stdout and a short escalation/flag summary
to stderr. Requires ANTHROPIC_API_KEY (a live run calls Claude).
"""

from __future__ import annotations

import sys
from pathlib import Path

import typer

from mediassist.orchestrator.pipeline import DischargePipeline, PipelineResult
from mediassist.orchestrator.state import SourceFile

app = typer.Typer(help="MediAssist AI — clinical discharge summary drafts.")


@app.callback()
def _root() -> None:
    """MediAssist AI — clinical discharge summary drafts.

    A callback is defined so ``run`` is exposed as a named subcommand
    (``mediassist run <path>``) rather than the implicit default command.
    """


def _media_type(path: Path) -> str:
    suffix = path.suffix.lower()
    return {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
    }.get(suffix, "application/pdf")


def run_summary(
    paths: list[Path], pipeline: DischargePipeline
) -> PipelineResult:
    """Core run logic, separated for testability (pipeline is injected)."""
    files = [
        SourceFile(
            document_id=p.name,
            data=p.read_bytes(),
            media_type=_media_type(p),
        )
        for p in paths
    ]
    return pipeline.run_from_files(files)


@app.command()
def run(
    paths: list[Path] = typer.Argument(..., help="Source record file(s)."),
) -> None:
    """Generate a discharge summary draft from one or more record files."""
    for p in paths:
        if not p.exists():
            typer.echo(f"File not found: {p}", err=True)
            raise typer.Exit(code=2)

    result = run_summary(paths, DischargePipeline.default())

    if result.halted:
        typer.echo(result.message, err=True)
        raise typer.Exit(code=1)

    if result.draft is not None:
        typer.echo(result.draft.markdown)

    if result.escalation and result.escalation.escalation_required:
        typer.echo("\n--- ESCALATIONS ---", err=True)
        for reason in result.escalation.reasons:
            typer.echo(f"  • {reason}", err=True)


def main() -> None:  # pragma: no cover - thin wrapper
    app()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(app())
