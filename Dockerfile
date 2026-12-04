# syntax=docker/dockerfile:1.7

# Stage 1: Build React/Vite frontend if frontend/package.json exists;
# otherwise create an empty frontend/dist so backend-only builds still succeed.
FROM --platform=linux/amd64 node:22-slim AS frontend

WORKDIR /src
COPY frontend/ ./frontend/

RUN if [ -f frontend/package.json ]; then \
      cd frontend && npm ci && npm run build; \
    else \
      mkdir -p frontend/dist; \
    fi


# Stage 2: Minimal Python 3.14 runtime using uv-locked dependencies.
FROM --platform=linux/amd64 python:3.14-slim AS runtime

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app

# Create non-root UID 1000 user with /tmp home so --read-only --tmpfs /tmp works cleanly.
RUN groupadd --gid 1000 appuser \
    && useradd --uid 1000 --gid 1000 --no-create-home --home-dir /tmp --shell /sbin/nologin appuser

# Install locked runtime dependencies into /app/.venv with precompiled bytecode.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --python /usr/local/bin/python3

# Copy application code, snapshot data (if present), and built frontend assets.
COPY --chown=1000:1000 contracts/ ./contracts/
COPY --chown=1000:1000 services/ ./services/
COPY --chown=1000:1000 scripts/ ./scripts/
COPY --chown=1000:1000 data/ ./data/
COPY --from=frontend --chown=1000:1000 /src/frontend/dist ./frontend/dist

RUN mkdir -p /app/data/snapshots/latest \
    && chown -R 1000:1000 /app/data

ENV DATA_SOURCE=snapshot \
    SNAPSHOT_DIR=/app/data/snapshots/latest \
    DUCKDB_PATH=/tmp/agri.duckdb \
    APP_BASE_PATH="" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    HOME=/tmp \
    PATH="/app/.venv/bin:$PATH"

USER 1000:1000
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3).read()"]

CMD ["uvicorn", "services.agent_api.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
