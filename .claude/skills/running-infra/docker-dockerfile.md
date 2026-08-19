# Dockerfile Best Practices

## Contents

- [1. Multi-stage builds](#1-multi-stage-builds)
- [2. Base image selection](#2-base-image-selection)
- [3. Layer caching strategy](#3-layer-caching-strategy)

## 1. Multi-stage builds

### Builder + runtime (standard pattern)

```dockerfile
# syntax=docker/dockerfile:1
ARG PYTHON_VERSION=3.14
ARG UV_VERSION=0.12

# --- Stage 0: grab uv binary ---
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

# --- Stage 1: build ---
FROM python:${PYTHON_VERSION}-slim AS build
COPY --from=uv /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

# Install deps first (cache-friendly)
COPY uv.lock pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-dev

# Copy source and install project
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

# --- Stage 2: runtime ---
FROM python:${PYTHON_VERSION}-slim AS runtime
COPY --link --from=build --chown=1001:1001 /app /app
WORKDIR /app
USER 1001
CMD ["python", "main.py"]
```

Key points:
- Build tools (uv, gcc, build headers) stay in `build` stage -- never reach runtime
- `--no-install-project` first pass installs only deps (cached until lock file changes)
- Second pass installs the project itself
- Runtime image has no build tools, no cache, no source duplication

### Test stage

Insert between build and runtime. Only built when targeted explicitly.

```dockerfile
FROM build AS test
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked
COPY tests/ tests/
RUN pytest tests/

FROM python:${PYTHON_VERSION}-slim AS runtime
COPY --from=build /app /app
```

Build test stage: `docker build --target test .`
Build runtime (skips test): `docker build --target runtime .` or just `docker build .`

### Multiple targets (monorepo)

Share a common base, diverge at CMD:

```dockerfile
FROM python:${PYTHON_VERSION}-slim AS base
COPY --link --from=build --chown=1001:1001 /app /app
WORKDIR /app
USER 1001

FROM base AS bot
CMD ["python", "main.py"]

FROM base AS api
CMD ["uvicorn", "api_main:create_app", "--factory", "--host", "0.0.0.0"]
```

Build specific target: `docker build --target bot -t myapp-bot .`

---

## 2. Base image selection

| Image | Compressed Size | Use Case | Tradeoffs |
|---|---|---|---|
| `python:3.14` (full) | ~350MB | CI builds needing gcc/make | Never use in production |
| `python:3.14-slim` | ~45MB | **Default choice** | Debian, glibc, all wheels work |
| `python:3.14-alpine` | ~17MB | Pure Python only | musl libc breaks C extensions (numpy, pandas, psycopg) |
| `gcr.io/distroless/python3` | ~25MB | Maximum security | No shell, no package manager, no debugging tools |

### Rules

- **Always pin the Debian codename**: `python:3.14-slim-trixie` (not just `slim`) -- bare `slim` is an alias that follows whatever Debian release the image currently defaults to (trixie today, bookworm before it), so it shifts the OS under you; check what it points at now in the [tag list](https://hub.docker.com/_/python/tags?name=3.14-slim)
- **Never use `latest` tag** -- implicit version changes break builds silently
- **Alpine is a trap** for data/ML projects -- musl incompatibility forces source compilation of C extensions, making builds slower and images larger than slim
- **Distroless** suits microservices where you never need to exec into the container

---

## 3. Layer caching strategy

### Golden rule: least-changing layers first

```
# Layer order (top = changes least, bottom = changes most)
FROM base                          # OS — changes quarterly
RUN apt-get install ...            # System deps — changes monthly
COPY uv.lock pyproject.toml ./     # Lock file — changes weekly
RUN uv sync ...                    # Python deps — changes weekly
COPY . .                           # Source code — changes every commit
RUN uv sync ... (project install)  # Project install — changes every commit
```

Every `COPY`/`ADD`/`RUN` creates a layer. When a layer's inputs change, **all subsequent layers are rebuilt**. Placing volatile content (source code) last preserves cached dependency layers.

### Cache mounts for package managers

Cache mounts persist across builds without being stored in the image:

```dockerfile
# uv (Python)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# pip (Python)
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-cache-dir -r requirements.txt

# apt (Debian)
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends libpq5
```

With cache mounts, `rm -rf /var/lib/apt/lists/*` is unnecessary -- the lists are in the mount, not the layer.

---
