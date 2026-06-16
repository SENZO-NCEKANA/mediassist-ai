"""FastAPI application for MediAssist. Routes contain no business logic."""

from mediassist.api.main import app, create_app

__all__ = ["app", "create_app"]
