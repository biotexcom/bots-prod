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
FROM python:${PYTHON_VERSION}-slim-bookworm AS build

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
FROM python:${PYTHON_VERSION}-slim-bookworm

ENV PYTHONUNBUFFERED=1

# Runtime system deps for Pillow (passport OCR) + locales for DatePicker
# (aiogram_calendar.SimpleCalendar reads month/weekday names via system
# locale; without ru_RU.UTF-8 / uz_UZ.UTF-8 the calendar falls back to
# English labels even when the trainee's UI language is ru/uz).
# ffmpeg (LAB2b): extracts the УЗИ-video frame montage off the event loop.
RUN <<EOF
apt-get update
apt-get install -y --no-install-recommends libjpeg62-turbo libwebp7 procps locales git ffmpeg
sed -i 's/^# *\(ru_RU.UTF-8 UTF-8\)/\1/' /etc/locale.gen
sed -i 's/^# *\(uz_UZ.UTF-8 UTF-8\)/\1/' /etc/locale.gen
locale-gen
rm -rf /var/lib/apt/lists/*
EOF

# Claude CLI: the engine uses the SDK-bundled self-contained binary in
# site-packages (claude_agent_sdk/_bundled/claude) — version pinned via uv.lock,
# read-only-container compatible. NO system npm CLI (it drifted: 2.1.156 vs
# bundled 2.1.170) and NO Node runtime needed.

# Non-root user
RUN groupadd -g 1001 app && \
    useradd -u 1001 -g app -m -d /app -s /bin/false app

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"
# The container runs read-only with HOME=/app; the `claude` CLI (spawned by the
# normalizer) must write its config/session/onboarding state somewhere writable.
# Point it at the `claude-auth` volume mounted at /app/.claude (the only writable
# path besides tmpfs /tmp). Without this the CLI hangs trying to write to the
# read-only $HOME and every normalization times out.
ENV CLAUDE_CONFIG_DIR="/app/.claude"
# Brains ship as committed `ai/**` (system_prompt injected with setting_sources=[]);
# there is no longer a build step that assembles bundles. setting_sources=[] does
# NOT block the CLI's auto-memory / ~/.claude.json, so disable it explicitly to
# keep each surface's prompt to its injected brain only.
ENV CLAUDE_CODE_DISABLE_AUTO_MEMORY=1

COPY --link --from=build --chown=1001:1001 /app .

USER app

# Smoke test — catch broken imports at build time
RUN python -V && python -Ic "import apps.call_bot"

# --proxy-headers + --forwarded-allow-ips=*: request.client.host must be the
# REAL client, not Caddy — the /files/{token} rate limiter keys on it (one
# shared bucket otherwise: spurious 429s for managers, a 30-req/min starve
# for an abuser). Trusting * is safe HERE ONLY because the api service
# publishes no ports — compose-network peers (Caddy) are the sole ingress.
CMD ["uvicorn", "main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--loop", "uvloop", "--timeout-graceful-shutdown", "25", "--proxy-headers", "--forwarded-allow-ips", "*"]
