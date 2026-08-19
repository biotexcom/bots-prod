# Python in Docker — Patterns Reference

## Contents

- [1. Package Managers Comparison](#1-package-managers-comparison)
- [2. uv in Docker](#2-uv-in-docker)
- [3. Base Image Selection](#3-base-image-selection)
- [4. Python Environment Variables](#4-python-environment-variables)
- [5. Virtual Environments in Docker](#5-virtual-environments-in-docker)
- [6. Multi-Stage Build — Complete Example](#6-multi-stage-build-complete-example)

## 1. Package Managers Comparison

| Feature | pip | poetry | uv |
|---|---|---|---|
| Speed | Baseline | ~1x pip | 10-100x pip |
| Lockfile | `requirements.txt` (manual) | `poetry.lock` (auto) | `uv.lock` (auto) |
| Docker cache | COPY requirements.txt first | Export to requirements.txt | Native two-step install |
| Docker pattern | `pip install --no-cache-dir -r requirements.txt` | `poetry export → pip install` | `uv sync --locked --no-dev` |
| Recommendation | Legacy projects only | Avoid in Docker (heavy install) | **Default choice** |

## 2. uv in Docker

```dockerfile
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
```

| Variable | Purpose |
|---|---|
| `UV_COMPILE_BYTECODE=1` | Precompile .pyc for faster startup |
| `UV_LINK_MODE=copy` | Copy files instead of hardlinks (works across layers) |
| `UV_PYTHON_DOWNLOADS=never` | Use system Python, don't download |

### Two-step install (maximize cache)
```dockerfile
# Step 1: deps only (cached until lock changes)
COPY uv.lock pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-dev

# Step 2: project code (rebuilds on source change)
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable
```

`--mount=type=cache` persists download cache across builds (builder-local, not in image).

Flags: `--locked` (fail if outdated), `--no-install-project` (deps only), `--no-dev` (skip test/lint), `--no-editable` (regular install).

## 3. Base Image Selection

| Image | Size | Use case | Gotchas |
|---|---|---|---|
| `python:3.14` | ~350MB | Building C extensions | Too large for production |
| `python:3.14-slim` | ~45MB | **Default production choice** | Missing gcc, libffi-dev |
| `python:3.14-alpine` | ~17MB | Size-critical deployments | musl breaks numpy, pandas, grpcio |
| `gcr.io/distroless/python3` | ~25MB | Maximum security | No shell, no pkg manager |

- **Always pin codename**: `python:3.14-slim-trixie` not `python:3.14-slim` — bare `slim` follows Debian's current default (trixie today, bookworm before it); verify the codename it resolves to in the [tag list](https://hub.docker.com/_/python/tags?name=3.14-slim)
- **Never alpine for data science** — musl libc forces source compilation (10x slower)
- **slim is default** — add only what you need via `apt-get install --no-install-recommends`

## 4. Python Environment Variables

```dockerfile
ENV PYTHONUNBUFFERED=1    # MANDATORY — logs appear in docker logs immediately
ENV UV_COMPILE_BYTECODE=1 # Precompile .pyc in builder for fast startup
ENV PYTHONPATH=/app       # Set if project isn't installed as a package
ENV PIP_DISABLE_PIP_VERSION_CHECK=1  # Suppress pip upgrade warnings
```

**PYTHONUNBUFFERED=1 is mandatory.** Without it: `docker logs` shows nothing until buffer flushes, container crash = lost logs.

**Do NOT set PYTHONDONTWRITEBYTECODE=1** in production — forces recompilation on every import. Only useful in dev with bind-mounted source.

## 5. Virtual Environments in Docker

Without venv, packages scatter across system dirs. With venv: one `COPY` moves everything to runtime stage.

```dockerfile
# Build stage
FROM python:3.14-slim-trixie AS build
ENV VIRTUAL_ENV=/app/.venv PATH="/app/.venv/bin:$PATH"
RUN python -m venv $VIRTUAL_ENV
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Runtime stage — only copy the venv
FROM python:3.14-slim-trixie
ENV PATH="/app/.venv/bin:$PATH"
COPY --from=build /app/.venv /app/.venv
```

uv creates `.venv` automatically — no manual `python -m venv` needed.

## 6. Multi-Stage Build — Complete Example

```dockerfile
# syntax=docker/dockerfile:1
ARG PYTHON_VERSION=3.14

FROM ghcr.io/astral-sh/uv:0.12 AS uv

FROM python:${PYTHON_VERSION}-slim-trixie AS build
COPY --from=uv /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

COPY uv.lock pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-dev
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

FROM python:${PYTHON_VERSION}-slim-trixie
ENV PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends tini libpq5 \
    && rm -rf /var/lib/apt/lists/*
RUN groupadd -g 1001 app && useradd -u 1001 -g app -d /app -s /bin/false app
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"
COPY --link --from=build --chown=1001:1001 /app .
USER app
RUN python -V && python -Ic "import myapp"  # smoke test
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"]
ENTRYPOINT ["tini", "--"]
CMD ["python", "main.py"]
```

**Why tini?** PID 1 doesn't get default signal handlers — SIGTERM is ignored. `tini` handles signal forwarding and zombie reaping. Alternative: `docker run --init`.
