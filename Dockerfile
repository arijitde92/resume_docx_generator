# ---------------------------------------------------------------------------
# Stage 1: builder — resolve and install dependencies into a virtualenv
# ---------------------------------------------------------------------------
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /srv

# Install third-party dependencies first so they cache independently of app code.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

# Install the application itself.
COPY app ./app
COPY README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# ---------------------------------------------------------------------------
# Stage 2: runtime — minimal image, non-root, healthchecked
# ---------------------------------------------------------------------------
FROM python:3.13-slim-bookworm AS runtime

LABEL maintainer="arijitde92" \
      description="Resume Generation Service — FastAPI on ECS Fargate"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    VIRTUAL_ENV=/srv/.venv \
    PATH="/srv/.venv/bin:$PATH"

RUN groupadd --system app && useradd --system --gid app --home-dir /srv app

WORKDIR /srv
COPY --from=builder --chown=app:app /srv/.venv ./.venv
COPY --from=builder --chown=app:app /srv/app ./app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)"]

# One worker per container: concurrency is bounded in-process (MAX_CONCURRENT_REQUESTS)
# and horizontal scale comes from running more containers/tasks.
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
