"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from mediassist import __version__
from mediassist.api.routes import audit, documents, summaries
from mediassist.db.session import create_all


@asynccontextmanager
async def _lifespan(app: FastAPI):
    create_all()  # idempotent table creation
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="MediAssist AI — Discharge Summary Draft Service",
        version=__version__,
        description=(
            "Generates discharge summary DRAFTS for clinician review. "
            "Never produces a final medical document."
        ),
        lifespan=_lifespan,
    )

    app.include_router(documents.router)
    app.include_router(summaries.router)
    app.include_router(audit.router)

    @app.get("/health", tags=["health"])
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    return app


app = create_app()
