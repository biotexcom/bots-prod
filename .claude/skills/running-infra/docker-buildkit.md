# BuildKit features, image-size reduction and the non-root user

## Contents

- [4. BuildKit features](#4-buildkit-features)
- [5. Reducing image size](#5-reducing-image-size)
- [6. Non-root user pattern](#6-non-root-user-pattern)

## 4. BuildKit features

Requires `DOCKER_BUILDKIT=1` (default since Docker 23.0) or `# syntax=docker/dockerfile:1` directive.

### Cache mounts

```dockerfile
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev
```

Persists cache directory across builds. Not included in image layers.
Use `sharing=locked` for apt (prevents concurrent apt corruption).

### Secret mounts

Pass secrets without baking them into layers:

```dockerfile
RUN --mount=type=secret,id=pip_index_url \
    PIP_INDEX_URL=$(cat /run/secrets/pip_index_url) \
    pip install -r requirements.txt
```

Build command: `docker build --secret id=pip_index_url,src=.pip_index_url .`

Secret is available only during that RUN instruction. Never appears in image layers or build cache.

### SSH mounts

Clone private repos without copying SSH keys into the image:

```dockerfile
RUN --mount=type=ssh git clone git@github.com:myorg/private-lib.git
```

Build command: `docker build --ssh default .`

### Heredoc syntax

Multi-line RUN without backslash escaping:

```dockerfile
RUN <<EOF
apt-get update
apt-get install -y --no-install-recommends libjpeg62-turbo libwebp7
rm -rf /var/lib/apt/lists/*
EOF
```

Also works for creating files inline:

```dockerfile
COPY <<EOF /app/config.ini
[database]
host=localhost
port=5432
EOF
```

### Parallel stage builds

Independent stages build in parallel automatically:

```dockerfile
FROM python:3.14-slim AS deps
RUN uv sync ...

FROM node:24 AS frontend
RUN npm ci && npm run build

FROM python:3.14-slim AS runtime
COPY --from=deps /app/.venv /app/.venv
COPY --from=frontend /app/dist /app/static
```

`deps` and `frontend` build concurrently. BuildKit analyzes the DAG and parallelizes independent branches.

---

## 5. Reducing image size

### Size impact by technique

| Technique | Typical Savings |
|---|---|
| Multi-stage (drop build tools) | 200-800MB |
| slim vs full base | 300+MB |
| `--no-install-recommends` | 20-100MB |
| Remove apt lists | 25-40MB |
| `pip --no-cache-dir` / uv cache mount | 50-200MB |
| `.dockerignore` (exclude .git, .venv) | 50-500MB of build context |

### Combine RUN commands for apt

Each RUN creates a layer. Deleting files in a later RUN does not reduce image size -- the files exist in the earlier layer. Combine install + cleanup in one RUN:

```dockerfile
# WRONG -- rm in separate layer doesn't reduce size
RUN apt-get update && apt-get install -y libpq5
RUN rm -rf /var/lib/apt/lists/*

# RIGHT -- single layer
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

# BEST -- cache mount (no cleanup needed, not in layer)
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends libpq5
```

### Always use --no-install-recommends

Prevents pulling suggested packages (X11 libs, man pages, etc.).

---

## 6. Non-root user pattern

```dockerfile
# In build stage or runtime
RUN groupadd -g 1001 app \
    && useradd -u 1001 -g app -m -d /app -s /bin/false app

WORKDIR /app

# Copy with ownership (no chown after copy)
COPY --link --from=build --chown=1001:1001 /app .

# Switch to non-root AFTER all privileged operations
USER app
```

Key points:
- **Fixed UID/GID (1001)**: predictable across containers, consistent file ownership on bind mounts
- **`-s /bin/false`**: no shell login for the user
- **`--chown` on COPY**: sets ownership during copy (single layer). Never `RUN chown -R` after COPY -- doubles the layer
- **`USER` directive last**: after apt-get, after COPY, before CMD/ENTRYPOINT
- **Numeric USER in production**: `USER 1001` not `USER app` -- avoids NSS lookup issues in distroless

---
