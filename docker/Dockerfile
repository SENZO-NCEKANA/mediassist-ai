# MediAssist AI — Discharge Summary Draft Service
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install dependencies first for better layer caching.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install .

# Non-root user for safety.
RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8000

# Secrets (ANTHROPIC_API_KEY, MEDIASSIST_ENCRYPTION_KEY, ...) are injected at
# runtime via environment, never baked into the image.
CMD ["uvicorn", "mediassist.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
