# .dockerignore, security scanning and a production Dockerfile

## Contents

- [11. .dockerignore](#11-dockerignore)
- [12. Security scanning](#12-security-scanning)
- [13. Complete production Dockerfile](#13-complete-production-dockerfile)

## 11. .dockerignore

Comprehensive patterns for a Python project:

```dockerignore
# Version control
.git

# Python artifacts
__pycache__
*.pyc
*.pyo
*.egg-info
.venv
venv

# Test and quality tools
tests
.pytest_cache
.mypy_cache
.ruff_cache
.coverage
htmlcov

# IDE
.idea
.vscode
*.swp
*.swo

# Environment and secrets
.env
.env.*
!.env.example

# Documentation (not needed in image)
docs
*.md
LICENSE

# Docker meta (prevent recursive context)
Dockerfile*
compose.yaml
docker-compose*.yml
.dockerignore

# CI/CD
.github
.gitlab-ci.yml

# Project-specific
.claude
db
supabase
*.csv
*.sqlite
```

Impact: without `.dockerignore`, `docker build` sends the entire directory as build context. A `.git` folder alone can be 50-500MB.

---

## 12. Security scanning

### Trivy (recommended)

```bash
# Scan image for vulnerabilities
trivy image --severity CRITICAL,HIGH myapp:latest

# Fail CI on critical/high findings
trivy image --severity CRITICAL,HIGH --exit-code 1 myapp:latest

# Scan Dockerfile for misconfigurations
trivy config --severity CRITICAL,HIGH Dockerfile
```

### Docker Scout

```bash
# Scan for CVEs
docker scout cves myapp:latest

# Compare with previous version
docker scout compare myapp:latest --to myapp:previous
```

### CI integration rules

1. **Scan on every build** -- catch new vulnerabilities immediately
2. **Fail pipeline on CRITICAL/HIGH** -- prevent deploying known-vulnerable images
3. **Rebuild base images weekly** -- pick up OS-level security patches
4. **Pin base image digests in production** -- `python:3.14-slim-trixie@sha256:abc...` prevents supply chain attacks

---

## 13. Complete production Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
ARG PYTHON_VERSION=3.14
ARG UV_VERSION=0.12

# --- Grab uv binary ---
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

# --- Build stage ---
FROM python:${PYTHON_VERSION}-slim-trixie AS build
COPY --from=uv /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

# System deps (if needed for compilation)
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc

# Install Python deps (cached until lock file changes)
COPY uv.lock pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-dev

# Copy source and install project
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

# --- Runtime base ---
FROM python:${PYTHON_VERSION}-slim-trixie AS base

# Runtime-only system deps (no -dev packages, no gcc)
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    libpq5 tini

# Non-root user
RUN groupadd -g 1001 app \
    && useradd -u 1001 -g app -m -d /app -s /bin/false app

WORKDIR /app
COPY --link --from=build --chown=1001:1001 /app .

USER 1001

LABEL org.opencontainers.image.title="call-bot" \
      org.opencontainers.image.source="https://github.com/myorg/call-bot"

ENTRYPOINT ["tini", "--"]

# --- Bot target ---
FROM base AS bot
STOPSIGNAL SIGINT
HEALTHCHECK NONE
CMD [".venv/bin/python", "main.py"]

# --- API target ---
FROM base AS api
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD [".venv/bin/python", "-c", \
         "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
CMD [".venv/bin/uvicorn", "api_main:create_app", "--factory", \
     "--host", "0.0.0.0", "--port", "8000"]
```

Build commands:
```bash
docker build --target bot -t call-bot:bot .
docker build --target api -t call-bot:api .
```
