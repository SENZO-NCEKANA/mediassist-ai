"""FastAPI dependencies: settings, DB session, storage, pipeline, and RBAC."""

from __future__ import annotations

from collections.abc import Callable, Iterator

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session, sessionmaker

from mediassist.config import Settings, get_settings
from mediassist.db.crypto import Crypto
from mediassist.db.session import get_engine
from mediassist.db.storage import Storage
from mediassist.orchestrator.pipeline import DischargePipeline

ALLOWED_ROLES = {"clinician", "admin"}


def settings_dep() -> Settings:
    return get_settings()


def get_crypto(settings: Settings = Depends(settings_dep)) -> Crypto:
    return Crypto.from_settings(settings)


def get_session() -> Iterator[Session]:
    factory = sessionmaker(bind=get_engine(), future=True)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_storage(
    session: Session = Depends(get_session),
    crypto: Crypto = Depends(get_crypto),
) -> Storage:
    return Storage(session, crypto)


def get_pipeline() -> DischargePipeline:
    """Build a fresh pipeline per request (overridden in tests)."""
    return DischargePipeline.default()


def require_role(*roles: str) -> Callable[..., str]:
    """RBAC dependency factory: requires a valid API key (if configured) and a
    permitted role supplied via the ``X-Role`` header."""

    allowed = set(roles) or ALLOWED_ROLES

    def _dependency(
        x_role: str | None = Header(default=None, alias="X-Role"),
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
        settings: Settings = Depends(settings_dep),
    ) -> str:
        if settings.api_key and x_api_key != settings.api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing API key.",
            )
        if not x_role or x_role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role not permitted. Allowed: {sorted(allowed)}.",
            )
        return x_role

    return _dependency
