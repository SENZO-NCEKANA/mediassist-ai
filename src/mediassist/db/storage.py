"""Storage service — encrypts on write, decrypts on read.

Keeps the database decoupled from the orchestrator: callers pass plain values
and this service handles id generation, encryption, and (de)serialisation.
"""

from __future__ import annotations

import json
import uuid

from sqlalchemy.orm import Session

from mediassist.db.crypto import Crypto
from mediassist.db.models import StoredDocument, SummaryRun


def _new_id() -> str:
    return uuid.uuid4().hex


class Storage:
    def __init__(self, session: Session, crypto: Crypto) -> None:
        self._session = session
        self._crypto = crypto

    # --- Documents ------------------------------------------------------------

    def save_document(self, *, filename: str, media_type: str, data: bytes) -> str:
        doc = StoredDocument(
            id=_new_id(),
            filename=filename,
            media_type=media_type,
            content=self._crypto.encrypt(data),
        )
        self._session.add(doc)
        self._session.flush()
        return doc.id

    def load_document(self, doc_id: str) -> tuple[str, str, bytes] | None:
        doc = self._session.get(StoredDocument, doc_id)
        if doc is None:
            return None
        return doc.filename, doc.media_type, self._crypto.decrypt(doc.content)

    # --- Runs -----------------------------------------------------------------

    def save_run(
        self,
        *,
        document_ids: list[str],
        draft_markdown: str | None,
        audit_jsonl: str,
        halted: bool,
        message: str | None,
        has_missing: bool,
        escalation_required: bool,
    ) -> str:
        run = SummaryRun(
            id=_new_id(),
            document_ids=json.dumps(document_ids),
            halted=halted,
            message=message,
            has_missing=has_missing,
            escalation_required=escalation_required,
            draft_ciphertext=(
                self._crypto.encrypt_text(draft_markdown)
                if draft_markdown is not None
                else None
            ),
            audit_ciphertext=self._crypto.encrypt_text(audit_jsonl),
        )
        self._session.add(run)
        self._session.flush()
        return run.id

    def load_run(self, run_id: str) -> dict | None:
        run = self._session.get(SummaryRun, run_id)
        if run is None:
            return None
        draft = (
            self._crypto.decrypt_text(run.draft_ciphertext)
            if run.draft_ciphertext is not None
            else None
        )
        return {
            "id": run.id,
            "created_at": run.created_at,
            "halted": run.halted,
            "message": run.message,
            "has_missing": run.has_missing,
            "escalation_required": run.escalation_required,
            "document_ids": json.loads(run.document_ids),
            "draft": draft,
        }

    def load_audit(self, run_id: str) -> list[dict] | None:
        run = self._session.get(SummaryRun, run_id)
        if run is None:
            return None
        jsonl = self._crypto.decrypt_text(run.audit_ciphertext)
        return [json.loads(line) for line in jsonl.splitlines() if line.strip()]
