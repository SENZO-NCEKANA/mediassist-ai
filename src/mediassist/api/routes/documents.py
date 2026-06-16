"""Document upload route. Stores the file encrypted at rest."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile

from mediassist.api.deps import get_storage, require_role
from mediassist.api.schemas import DocumentUploadResponse
from mediassist.db.storage import Storage

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    storage: Storage = Depends(get_storage),
    _role: str = Depends(require_role("clinician", "admin")),
) -> DocumentUploadResponse:
    data = await file.read()
    filename = file.filename or "upload"
    media_type = file.content_type or "application/octet-stream"
    doc_id = storage.save_document(
        filename=filename, media_type=media_type, data=data
    )
    return DocumentUploadResponse(
        document_id=doc_id, filename=filename, media_type=media_type
    )
