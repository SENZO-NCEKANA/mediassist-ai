"""SQLAlchemy ORM models. PHI-bearing columns store ciphertext only."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mediassist.db.session import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class StoredDocument(Base):
    """An uploaded source document, encrypted at rest."""

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    filename: Mapped[str] = mapped_column(String(512))
    media_type: Mapped[str] = mapped_column(String(128))
    # Encrypted file bytes — never stored in plaintext.
    content: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class SummaryRun(Base):
    """A pipeline run: the encrypted draft plus PHI-free run metadata.

    ``draft_ciphertext`` and ``audit_ciphertext`` are encrypted at rest. The
    boolean flags and message are safe (non-PHI) operational metadata.
    """

    __tablename__ = "summary_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    document_ids: Mapped[str] = mapped_column(Text)  # JSON array of doc ids

    halted: Mapped[bool] = mapped_column(Boolean, default=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    has_missing: Mapped[bool] = mapped_column(Boolean, default=False)
    escalation_required: Mapped[bool] = mapped_column(Boolean, default=False)

    # Encrypted draft markdown (may be null when the run halted).
    draft_ciphertext: Mapped[bytes | None] = mapped_column(
        LargeBinary, nullable=True
    )
    # Encrypted audit trail (JSONL). PHI-free, but encrypted per requirements.
    audit_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
