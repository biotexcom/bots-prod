# syntax=docker/dockerfile:1

ARG PYTHON_VERSION=3.13
ARG UV_VERSION=0.7.12

# ===========================================
# Stage 0: UV binary
# ===========================================
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

# ===========================================
# Stage 1: Builder — install dependencies
# ===========================================
FROM python:${PYTHON_VERSION}-slim AS build

COPY --from=uv /uv /uvx /bin/

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# Install dependencies first (cached layer — changes rarely)
COPY uv.lock pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-dev

# Copy application code and install project
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

# ===========================================
# Stage 2: Runtime — minimal image
# ===========================================
FROM python:${PYTHON_VERSION}-slim

ENV PYTHONUNBUFFERED=1

# Runtime system deps for Pillow (passport OCR)
RUN <<EOF
apt-get update
apt-get install -y --no-install-recommends libjpeg62-turbo libwebp7
rm -rf /var/lib/apt/lists/*
EOF

# Non-root user
RUN groupadd -g 1001 app && \
    useradd -u 1001 -g app -m -d /app -s /bin/false app

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"

COPY --link --from=build --chown=1001:1001 /app .

USER app

# Smoke test — catch broken imports at build time
RUN python -V && python -Ic "import call_bot"

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"]

# aiogram handles SIGINT, not SIGTERM
STOPSIGNAL SIGINT

CMD ["python", "main.py"]
