#######################################################
# Stage 1: Builder
#######################################################
FROM python:3.12-slim AS builder

LABEL org.opencontainers.image.source="https://github.com/jchavesm64/faro-einvoice"

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Copy dependency files first to leverage Docker cache
COPY pyproject.toml uv.lock ./

# Install dependencies
RUN uv sync --frozen --no-cache --no-dev

# Copy application source
COPY app ./app

COPY .python-version ./

#######################################################
# Stage 2: Production image
#######################################################
FROM python:3.12-slim

ARG VERSION=dev

LABEL org.opencontainers.image.title="faro-einvoice" \
  org.opencontainers.image.description="FastAPI microservice" \
  org.opencontainers.image.version=$VERSION \
  org.opencontainers.image.vendor="arayaroma" \
  org.opencontainers.image.source="https://github.com/jchavesm64/faro-einvoice" \
  org.opencontainers.image.licenses="MIT"

WORKDIR /app

# Create non-root user
RUN groupadd -g 1001 appuser \
  && useradd -r -u 1001 -g appuser appuser

# Copy virtual environment and application from builder
COPY --from=builder --chown=appuser:appuser /app/.venv ./.venv
COPY --from=builder --chown=appuser:appuser /app/app ./app

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PORT=8000
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

# Run as non-root user
USER appuser

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]