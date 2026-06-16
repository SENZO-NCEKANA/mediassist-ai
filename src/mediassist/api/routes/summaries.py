"""Summary generation route. Runs the orchestrator over stored documents."""

from __future__ import annotations

from anthropic import APIError
from fastapi import APIRouter, Depends, HTTPException, status

from mediassist.api.deps import get_pipeline, get_storage, require_role
from mediassist.api.schemas import SummaryRequest, SummaryResponse
from mediassist.db.storage import Storage
from mediassist.llm.client import LLMError
from mediassist.orchestrator.pipeline import DischargePipeline
from mediassist.orchestrator.state import SourceFile

router = APIRouter(prefix="/summaries", tags=["summaries"])


@router.post("", response_model=SummaryResponse)
def create_summary(
    request: SummaryRequest,
    storage: Storage = Depends(get_storage),
    pipeline: DischargePipeline = Depends(get_pipeline),
    _role: str = Depends(require_role("clinician", "admin")),
) -> SummaryResponse:
    if not request.document_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one document_id is required.",
        )

    files: list[SourceFile] = []
    for doc_id in request.document_ids:
        loaded = storage.load_document(doc_id)
        if loaded is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document {doc_id} not found.",
            )
        filename, media_type, data = loaded
        files.append(
            SourceFile(document_id=doc_id, data=data, media_type=media_type)
        )

    try:
        result = pipeline.run_from_files(files)
    except (LLMError, APIError) as exc:
        # Upstream model failure (e.g. refusal, rate limit, or no credits).
        # Surface a clean error rather than a 500; no partial draft is saved.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Upstream model error — draft not generated: {exc}",
        ) from exc

    audit_jsonl = "\n".join(e.model_dump_json() for e in result.audit_trail)
    draft_markdown = result.draft.markdown if result.draft else None
    has_missing = result.draft.has_missing if result.draft else False
    escalation_required = (
        result.escalation.escalation_required if result.escalation else False
    )
    reasons = result.escalation.reasons if result.escalation else []

    run_id = storage.save_run(
        document_ids=request.document_ids,
        draft_markdown=draft_markdown,
        audit_jsonl=audit_jsonl,
        halted=result.halted,
        message=result.message,
        has_missing=has_missing,
        escalation_required=escalation_required,
    )

    return SummaryResponse(
        run_id=run_id,
        halted=result.halted,
        message=result.message,
        has_missing=has_missing,
        escalation_required=escalation_required,
        escalation_reasons=reasons,
        draft=draft_markdown,
    )
