"""Audit retrieval route. Returns the PHI-free, decrypted audit trail."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from mediassist.api.deps import get_storage, require_role
from mediassist.api.schemas import AuditResponse
from mediassist.db.storage import Storage

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/{run_id}", response_model=AuditResponse)
def get_audit(
    run_id: str,
    storage: Storage = Depends(get_storage),
    _role: str = Depends(require_role("clinician", "admin")),
) -> AuditResponse:
    events = storage.load_audit(run_id)
    if events is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run {run_id} not found.",
        )
    return AuditResponse(run_id=run_id, events=events)
